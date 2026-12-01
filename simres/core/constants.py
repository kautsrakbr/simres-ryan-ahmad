"""Unit constants for the field-unit black-oil model.

Everything in the engine is expressed in the PRD's field unit set:
ft, psia, md, cp, day, STB, scf. Reservoir volumes use cubic feet (rcf)
and formation volume factors are converted from rb/unit to rcf/unit with
FT3_PER_BBL so that accumulation and flux share one unit system.
"""

FT3_PER_BBL = 5.615
# Darcy constant for rcf, cp, md, ft, psi, day. This is the PRD's
# c = 0.006328, equal to 0.001127 * 5.615.
TRANSMISSIBILITY_FACTOR = 0.006328
MIN_PRESSURE = 14.7
DEFAULT_PRESSURE = 3000.0
