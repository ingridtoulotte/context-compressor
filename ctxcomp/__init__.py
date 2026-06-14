"""context-compressor — lossless-first semantic compression for LLM context.

Public API:
    from ctxcomp import compress
    result = compress(text, mode="auto", target=0.65)
    print(result.ratio, result.kept_tokens)

See ctxcomp.formats for export and ctxcomp.validate for the trust layer.
"""
from .compress import CompressResult, compress
from .validate import validate

__version__ = "0.1.0"
__all__ = ["compress", "validate", "CompressResult", "__version__"]
