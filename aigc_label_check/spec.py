FIELDS = ("Label", "ContentProducer", "ProduceID", "ReservedCode1", "ContentPropagator", "PropagateID", "ReservedCode2")
CONTAINERS = {
    "png-xmp": ("iTXt XMP property TC260:AIGC", "bare"),
    "png-text": ("tEXt keyword AIGC", "wrapped"),
    "jpeg-xmp": ("APP1 XMP property TC260:AIGC", "bare"),
    "jpeg-exif": ("EXIF UserComment", "wrapped"),
    "mp4": ("moov.udta.meta key AIGC", "bare"),
    "mkv": ("Segment.Tags.Tag.SimpleTag with TagName AIGC", "bare"),
    "mp3": ("ID3v2 TXXX description AIGC", "bare"),
    "flac": ("VORBIS_COMMENT key AIGC", "bare"),
    "wav": ("RIFF sub-chunk id AIGC", "bare"),
    "docx": ("docProps/custom.xml property AIGC", "bare"),
    "pdf": ("Document Information Dictionary key /AIGC", "bare"),
}
