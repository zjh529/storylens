from app.schemas.extraction import LongText, ShortText, StrictExtractionModel


class EmbeddedWorkSummary(StrictExtractionModel):
    title: ShortText
    summary: LongText
    connection_to_frame: LongText


class BookSynthesis(StrictExtractionModel):
    overview: LongText
    frame_summary: LongText
    embedded_works: list[EmbeddedWorkSummary]
    structural_note: LongText
