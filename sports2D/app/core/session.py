"""Mémorise le dernier réglage de l'interface (dans data/, ignoré par Git)."""
import json


def save(path, variables):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({k: v.get() for k, v in variables.items()}), encoding="utf-8")


def load(path, variables):
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
        for key, var in variables.items():  # l'ordre compte : le préréglage en premier
            if key in values:
                var.set(values[key])
    except (OSError, ValueError, TypeError):
        pass
