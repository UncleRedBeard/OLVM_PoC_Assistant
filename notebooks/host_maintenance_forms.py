"""Typed maintenance controls, including bounded horizons and nested evidence."""

from html import escape
from session_mode import widgets as w
from preparation_model import require
from template_vm_catalog import BOOL, QUALREF, REF, integer, POS
from template_vm_ui import TypedForm, INTEGER_FIELDS, initial, full_layout

NUMBERS = set(INTEGER_FIELDS) | {
    "index",
    "interval_ms",
    "max_samples",
    "max_duration_ms",
    "uncertainty_ms",
    "placement_generation",
    "cutoff_seq",
    "generation",
    "status_horizon_ms",
}


class MaintenanceForm:
    """Use individual controls for every scalar, reference and collection member."""

    def __init__(self, schema, value, changed, label="", clock_hints=False):
        schema = getattr(schema, "form_schema", schema)
        self.schema = schema
        self.children = {}
        self.items = []
        self.optional = self.control = self.delegate = None
        self.qualification_kind = None
        heading = w.HTML("<b>" + escape(label.replace("_", " ")) + "</b>")
        if getattr(schema, "qualification_ref", False):
            from host_maintenance_catalog import SOURCES

            self.qualification_kind = w.Dropdown(
                options=("Source catalogue", "Earlier evidence"),
                value=(
                    "Earlier evidence"
                    if isinstance(value, dict)
                    else "Source catalogue"
                ),
                description="Qualification type",
                layout=full_layout(),
            )
            self.qualification_source = w.Dropdown(
                options=SOURCES,
                value=value if value in SOURCES else SOURCES[0],
                description="Source ID",
                layout=full_layout(),
            )
            self.qualification_ref = MaintenanceForm(
                REF,
                value if isinstance(value, dict) else form_initial(REF),
                changed,
                "Earlier source or check reference",
                clock_hints,
            )
            box = w.VBox()

            def show_qualification(change=None):
                box.children = (
                    (
                        self.qualification_ref.view
                        if self.qualification_kind.value == "Earlier evidence"
                        else self.qualification_source
                    ),
                )
                if change is not None:
                    changed()

            self.qualification_kind.observe(show_qualification, names="value")
            self.qualification_source.observe(lambda c: changed(), names="value")
            show_qualification()
            self.view = w.VBox([heading, self.qualification_kind, box])
        elif schema is QUALREF:
            self.delegate = TypedForm(QUALREF, value, changed, label)
            self.view = self.delegate.view
        elif hasattr(schema, "nullable"):
            self.optional = w.Checkbox(
                value=value is None,
                description="Not collected / not applicable",
                indent=False,
            )
            self.inner = MaintenanceForm(
                schema.nullable,
                form_initial(schema.nullable) if value is None else value,
                changed,
                label,
                clock_hints,
            )
            self.optional.observe(lambda c: changed(), names="value")
            self.view = w.VBox([heading, self.optional, self.inner.view])
        elif isinstance(schema, dict):
            value = value if isinstance(value, dict) else form_initial(schema)
            self.children = {
                key: MaintenanceForm(
                    sub, value.get(key, form_initial(sub)), changed, key, clock_hints
                )
                for key, sub in schema.items()
            }
            self.view = w.VBox(
                [heading] + [child.view for child in self.children.values()]
            )
        elif hasattr(schema, "item_schema"):
            values = value if isinstance(value, list) else form_initial(schema)
            self.items = [
                MaintenanceForm(schema.item_schema, item, changed, label, clock_hints)
                for item in values
            ]
            box = w.VBox([item.view for item in self.items])
            message = w.HTML()
            add = w.Button(description="Add draft item")
            remove = w.Button(description="Remove last draft item")

            def change_items(adding):
                try:
                    if adding:
                        require(
                            len(self.items) < schema.maximum,
                            "Collection limit reached.",
                        )
                        self.items.append(
                            MaintenanceForm(
                                schema.item_schema,
                                form_initial(schema.item_schema),
                                changed,
                                label,
                                clock_hints,
                            )
                        )
                    else:
                        require(
                            len(self.items) > schema.minimum,
                            "Required item cannot be removed.",
                        )
                        self.items.pop()
                    box.children = tuple(item.view for item in self.items)
                    message.value = ""
                    changed()
                except ValueError as exc:
                    message.value = "<p>" + escape(str(exc)) + "</p>"

            add.on_click(lambda _: change_items(True))
            remove.on_click(lambda _: change_items(False))
            self.view = w.VBox([heading, box, w.HBox([add, remove]), message])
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
                from standalone_template_vm_guide import clock_help

                self.view = w.VBox(
                    [
                        self.control,
                        w.HTML(
                            clock_help(
                                "Use the actual event or observation time, including its UTC offset."
                            )
                        ),
                    ]
                )

    def value(self):
        if self.qualification_kind:
            return (
                self.qualification_ref.value()
                if self.qualification_kind.value == "Earlier evidence"
                else self.qualification_source.value
            )
        if self.delegate:
            return self.delegate.value()
        if self.optional is not None:
            return None if self.optional.value else self.inner.value()
        if isinstance(self.schema, dict):
            return {key: child.value() for key, child in self.children.items()}
        if hasattr(self.schema, "item_schema"):
            return [item.value() for item in self.items]
        return self.control.value


def form_initial(schema):
    """Generate blank typed values while honoring closed custom form shapes."""
    schema = getattr(schema, "form_schema", schema)
    if isinstance(schema, dict):
        return {key: form_initial(sub) for key, sub in schema.items()}
    if hasattr(schema, "item_schema"):
        return [form_initial(schema.item_schema) for _ in range(schema.minimum)]
    return initial(schema)
