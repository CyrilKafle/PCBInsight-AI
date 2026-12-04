"""One source for the coverage wording every surface shows.

The HTML report, the try-it demo, the PDF and the dashboard (through the
``known_limits`` field of ``/api/review``) all read these strings, so what the
tool says it does and does not check is worded the same everywhere. A test
asserts that each surface contains them."""

# Shown under a subscore that has no checks feeding it.
NA_LABEL = "no checks yet, not in overall"
NA_TITLE = "Not evaluated: no checks feed this area, so it is left out of the overall score."

# One sentence for score summaries.
NA_SENTENCE = "Areas with no checks show N/A and are left out of the overall score."

KNOWN_LIMITS: tuple[str, ...] = (
    "The 0 to 100 score has no pass threshold. It summarizes deductions and is not a certification.",
    "Documentation has no checks yet, so it shows N/A and is left out of the overall score. "
    "A score of 100 in an area means no deductions were found, not that the area was validated.",
    "Rule weights are set by hand for each rule. They are not probabilities and have not been "
    "calibrated against labelled boards.",
    "Dangling-end detection compares endpoints to pads, vias and traces within a position tolerance, "
    "so it can flag ends that are actually connected. That is why those findings carry a low rule weight.",
    "Manufacturability checks cover trace width, annular ring and via density only. "
    "Silkscreen-over-pad and copper-sliver checks are not implemented.",
    "Only the .kicad_pcb layout is analyzed. Schematics, netlists, pad shapes and copper arcs are not "
    "read; see the input notes for anything skipped on this board.",
)
