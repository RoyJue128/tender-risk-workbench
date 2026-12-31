def test_intentional_ci_gate_drill() -> None:
    """Explicitly labeled CI gate failure drill (Manual Ch.07)."""
    assert False, "Intentional failure to prove CI blocks merging to main"
