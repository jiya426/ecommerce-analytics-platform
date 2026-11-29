# Compute policies

Three policies, one per workload type. Create each in Databricks under
**Compute > Policies > Create policy** and paste the JSON into **Definitions**.

| Policy name | File | Workload | Max compute per user |
|---|---|---|---|
| `ecommerce-dev-interactive` | `ecommerce_dev_interactive.json` | Interactive development notebooks | 1 |
| `ecommerce-jobs` | `ecommerce_jobs.json` | Classic job clusters (fallback when serverless is not used) | - |
| `ecommerce-pipelines` | `ecommerce_pipelines.json` | Classic Lakeflow pipeline clusters (fallback when serverless is not used) | - |

## Design decisions

- **Single node, `Standard_D4ds_v5` (4 vCPU, 16 GB), fixed.** The Azure free-trial
  subscription has a regional quota of 4 vCPUs, so any larger or multi-node
  cluster would fail to start. Fixing the size makes the constraint explicit.
- **Auto-termination 10-30 minutes** on interactive compute: idle clusters stop
  automatically (cost control).
- **Photon off (`runtime_engine = STANDARD`)**: Photon consumes more DBUs; data
  volumes here do not justify it.
- **On-demand VMs**: spot capacity is not reliable on a 4-vCPU quota.
- **Latest LTS runtime (`auto:latest-lts`)**: supported runtime, and new enough
  to read tables protected by row filters and column masks on dedicated compute.
- **Dedicated access mode (`SINGLE_USER`)**: each cluster belongs to one
  identity (a person or the service principal).
- **Mandatory tags** (`project`, `environment`, `workload`) so Azure Cost
  Management can attribute spend per workload and environment.
- Primary compute for jobs, pipelines and SQL is **serverless**, which does not
  use the subscription vCPU quota. The jobs and pipelines policies govern the
  classic fallback.

## Permissions

- `ecommerce-dev-interactive`: CAN_USE for developers.
- `ecommerce-jobs`, `ecommerce-pipelines`: CAN_USE for service principal
  `sp-ecommerce-analytics` (Application ID `44c20876-5ec2-4c7d-b71a-140723a4cca3`).
- Unrestricted cluster creation is not granted to the service principal.
