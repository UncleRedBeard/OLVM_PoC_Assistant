"""Typed migration inputs, including bounded integers and optional latency."""

from html import escape
from session_mode import widgets as w
from preparation_model import require
from template_vm_catalog import BOOL, QUALREF, integer, POS
from template_vm_ui import TypedForm, INTEGER_FIELDS, initial, full_layout

NUMBERS = set(INTEGER_FIELDS) | {
    "index",
    "interval_ms",
    "max_samples",
    "max_duration_ms",
    "uncertainty_ms",
    "placement_generation",
    "cutoff_seq",
}


class MigrationForm:
    def __init__(self, schema, value, changed, label="", clock_hints=False):
        self.schema = schema
        self.children = {}
        self.items = []
        self.optional = None
        self.control = None
        self.delegate = None
        if schema is QUALREF:
            self.delegate = TypedForm(schema, value, changed, label)
            self.view = self.delegate.view
        elif hasattr(schema, "nullable"):
            self.optional = w.Checkbox(
                value=value is None,
                description="Not collected / not applicable",
                indent=False,
            )
            self.inner = MigrationForm(
                schema.nullable,
                initial(schema.nullable) if value is None else value,
                changed,
                label,
                clock_hints,
            )
            self.optional.observe(lambda c: changed(), names="value")
            self.view = w.VBox(
                [
                    w.HTML("<b>" + escape(label.replace("_", " ")) + "</b>"),
                    self.optional,
                    self.inner.view,
                ]
            )
        elif isinstance(schema, dict):
            value = value if isinstance(value, dict) else initial(schema)
            self.children = {
                k: MigrationForm(
                    sub, value.get(k, initial(sub)), changed, k, clock_hints
                )
                for k, sub in schema.items()
            }
            self.view = w.VBox(
                [w.HTML("<h4>" + escape(label.replace("_", " ")) + "</h4>")]
                + [child.view for child in self.children.values()]
            )
        elif hasattr(schema, "item_schema"):
            self.items = [
                MigrationForm(schema.item_schema, v, changed, label, clock_hints)
                for v in value
                if isinstance(value, list)
            ]
            box = w.VBox([item.view for item in self.items])
            add = w.Button(description="Add draft item")
            remove = w.Button(description="Remove last draft item")

            def add_item(_):
                require(len(self.items) < schema.maximum, "Collection limit reached.")
                self.items.append(
                    MigrationForm(
                        schema.item_schema,
                        initial(schema.item_schema),
                        changed,
                        label,
                        clock_hints,
                    )
                )
                box.children = tuple(item.view for item in self.items)
                changed()

            def remove_item(_):
                require(
                    len(self.items) > schema.minimum, "Required item cannot be removed."
                )
                self.items.pop()
                box.children = tuple(item.view for item in self.items)
                changed()

            add.on_click(add_item)
            remove.on_click(remove_item)
            self.view = w.VBox(
                [
                    w.HTML("<h4>" + escape(label.replace("_", " ")) + "</h4>"),
                    box,
                    w.HBox([add, remove]),
                ]
            )
        else:
            args = dict(
                description=label.replace("_", " "),
                style={"description_width": "220px"},
                layout=full_layout(),
            )
            if hasattr(schema, "choices"):
                self.control = w.Dropdown(
                    options=schema.choices,
                    value=value if value in schema.choices else schema.choices[0],
                    **args
                )
            elif schema is BOOL or type(value) is bool:
                self.control = w.Checkbox(value=bool(value), indent=False, **args)
            elif label == "latency_ms":
                self.control = w.FloatText(
                    value=value if type(value) in (int, float) else 0.0, **args
                )
            elif label in NUMBERS or schema in (integer, POS) or type(value) is int:
                self.control = w.IntText(
                    value=value if type(value) is int else 0, **args
                )
            else:
                self.control = w.Text(value="" if value is None else str(value), **args)
            self.control.observe(lambda c: changed(), names="value")
            self.view = self.control
            if clock_hints and label.endswith("_at"):
                from standalone_live_migration_guide import CLOCK

                self.view = w.VBox([self.control, w.HTML(CLOCK)])

    def value(self):
        if self.delegate:
            return self.delegate.value()
        if self.optional is not None:
            return None if self.optional.value else self.inner.value()
        if isinstance(self.schema, dict):
            return {k: child.value() for k, child in self.children.items()}
        if hasattr(self.schema, "item_schema"):
            return [item.value() for item in self.items]
        return self.control.value
