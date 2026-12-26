# skills/defect-diagnosis/scripts Agent Contract

`show_settings.py` shows settings files without their values. An agent runs it
when it needs it; no hook starts it.

Rules:

- It never prints a value, nor a bare key that it could take for a name. In
  doubt it hides the whole line.
- It guards against printing a secret by accident, not against someone who tries
  to get around it.
- It uses the standard library only, reads its files and changes nothing.

Validation:

- `python3 skills/defect-diagnosis/scripts/test_show_settings.py`
