# Diagram sources

The diagrams in `docs/images/` are generated, so they stay in step with the platform.
Run from the repository root (Python 3, Graphviz `dot`, `rsvg-convert` for PNG):

```bash
python docs/diagrams/architecture.py   # -> docs/images/architecture_diagram.svg
python docs/diagrams/data_flow.py      # -> docs/images/data_flow_diagram.svg
# ER diagram from a Unity Catalog information_schema.columns export (CSV):
python docs/diagrams/data_model_er.py staging_columns.csv er.dot && dot -Tsvg er.dot -o docs/images/data_model_gold_er.svg
rsvg-convert -z 2 docs/images/architecture_diagram.svg -o docs/images/architecture_diagram.png
```
