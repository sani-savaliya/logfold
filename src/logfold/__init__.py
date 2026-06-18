"""logfold — log template parsing and lossless compression via Drain.

Drain reference: He et al., "Drain: An Online Log Parsing Approach with
Fixed Depth Tree", ICWS 2017.
"""

__version__ = "0.1.0"

from logfold.drain import Drain, Template
from logfold.codec import compress, decompress, serialize, deserialize

__all__ = [
    "Drain",
    "Template",
    "compress",
    "decompress",
    "serialize",
    "deserialize",
    "__version__",
]
