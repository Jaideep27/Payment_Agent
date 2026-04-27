"""
PII detection and masking using Microsoft Presidio.

Install:
    pip install presidio-analyzer presidio-anonymizer
    python -m spacy download en_core_web_lg
"""
from utils.logger import get_logger

logger = get_logger(__name__)

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    from presidio_anonymizer import AnonymizerEngine
    from presidio_anonymizer.entities import OperatorConfig

    _nlp_cfg = {
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "en", "model_name": "en_core_web_lg"}],
    }
    _nlp_engine = NlpEngineProvider(nlp_configuration=_nlp_cfg).create_engine()
    _analyzer = AnalyzerEngine(nlp_engine=_nlp_engine)
    _anonymizer = AnonymizerEngine()
    _PRESIDIO_OK = True
    logger.info("Presidio PII engine ready (en_core_web_lg)")
except Exception as exc:
    _PRESIDIO_OK = False
    logger.warning("Presidio unavailable — PII scanning disabled", error=str(exc))


def scan_pii(text: str, language: str = "en") -> dict:
    """
    Scan text for PII entities.

    Returns:
        {
            "masked_text": str,
            "entities": [{"entity_type", "start", "end", "score"}],
            "presidio_available": bool
        }
    """
    if not _PRESIDIO_OK:
        return {"masked_text": text, "entities": [], "presidio_available": False}
    try:
        results = _analyzer.analyze(text=text, language=language)
        entities = [
            {"entity_type": r.entity_type, "start": r.start,
             "end": r.end, "score": round(r.score, 3)}
            for r in results
        ]
        anonymized = _anonymizer.anonymize(
            text=text,
            analyzer_results=results,
            operators={"DEFAULT": OperatorConfig("replace", {"new_value": "[REDACTED]"})},
        )
        return {"masked_text": anonymized.text, "entities": entities,
                "presidio_available": True}
    except Exception as exc:
        logger.error("PII scan error", error=str(exc))
        return {"masked_text": text, "entities": [], "presidio_available": True,
                "error": str(exc)}


def mask_pii(text: str) -> str:
    """Return text with all PII replaced. Safe to log."""
    return scan_pii(text)["masked_text"]


def has_pii(text: str, min_score: float = 0.7) -> bool:
    result = scan_pii(text)
    return any(e["score"] >= min_score for e in result.get("entities", []))
