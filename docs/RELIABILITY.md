# How the API decides which fields to return

## Reading a TD3 page

The upper MRZ row identifies the document, issuer and names. The lower row carries the document number, nationality, birth date, sex, expiry and optional data. Each row has 44 character positions. Date of issue and place of birth require separate visual evidence. [ICAO Doc 9303 Part 4, §4.2.2](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p4_cons_en.pdf#page=26)

The reader checks the printed digits on the passport number, birth date, expiry and optional data. A fifth digit covers lower-row positions 1–10, 14–20 and 22–43 together, counting from one. For each check it multiplies the character values by a repeating 7, 3, 1 sequence and takes the sum modulo ten. With all-filler optional data the optional-field digit can be zero or a filler. Names, issuing country, nationality and sex lie outside the composite calculation. [ICAO Doc 9303 Part 3, §4.9 and Appendix A](https://www.icao.int/publications/documents/9303_p3_cons_en.pdf#page=51) · [Part 4, lower-row positions](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p4_cons_en.pdf#page=28)

The Tesseract adapter reads upright images locally. It detects rows of equally spaced ink in the lower half and estimates filler positions from repeated chevron shapes. It sends cropped runs of characters through the installed English LSTM recognizer. Each alphabet and crop must produce the observed cell count. Two contrast and segmentation settings must agree at each accepted position. Separately, sparse-text OCR reads the visual inspection zone (VIZ) twice, using nearby English labels to associate values with fields. The executable version and the SHA-256 of the installed weight file identify the OCR model in the API. [Tesseract segmentation modes](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) · [Tesseract TSV output](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html)

## Decision rules in the evidence-aware endpoint

| Situation | Decision |
| --- | --- |
| MRZ identification | Require the upper-row P marker and at least two valid, calendar/format-checked lower-row fields among number, birth and expiry. |
| VIZ-only identification | Require a passport heading on both views and at least two corroborated labeled values. A decodable image with insufficient evidence produces an unreadable result. |
| Two views agree on a localized MRZ field | Accept a syntactically valid field. Number and dates require their individual check. A failed composite also withholds those three fields. An unobserved digit is reported as unknown. |
| Checksum passes but the VIZ contradicts the MRZ | Return null for that field and suppress the raw MRZ. Other independently supported fields can still be returned. |
| Full raw MRZ requested | Require two agreeing lines with a parsed passport number, issuer, nationality, primary name, both valid dates and five passing checks. A truncated printed primary name may appear in a literal MRZ transcription. An all-filler number can pass the numerical checksum and still fails this content check. |
| Date contains only two year digits | Preserve the full-year ambiguity by returning null for the ISO field. The exact printed YYMMDD may remain visible in an accepted MRZ. |
| Full visual date | Require a corroborated four-digit year and a valid calendar date. If a checked MRZ date is available the last two year digits, month and day must match. The parser accepts ISO, unambiguous separated numeric dates and day + English month name + four-digit year. |
| Dates conflict | Reject both members of an inconsistent birth/issue/expiry pair. A future birth date is also withheld. |
| Name spelling | Prefer corroborated VIZ spelling when either an accent-insensitive or supported transliteration agrees with the MRZ. Unsupported differences trigger abstention. A possibly truncated MRZ name cannot supply the full name. |
| Unchecked visual-only value | Require two agreeing, labeled readings and field-specific syntax. An unconfirmed place of birth or issue date stays null. |

`validation.fields` reports a state, evidence zones and a reason for each field. `unsupported` with `requires_labeled_visual_value` means the MRZ has no such position and the adapter supplied no usable VIZ reading. Image evidence often cannot distinguish a genuinely absent label from obscured printing. `checks` uses true for a passing check, false for a failing check and null when no check could be decided.

The Tesseract evidence path uses character counts, agreement, grammar and checksum gates. The Tesseract legacy endpoint retains its original OCR-score cutoffs and six-digit date contract. Repeated views of one recognizer can agree on the same error. A successful checksum demonstrates internal consistency, and the present system has no document-authentication or chip-verification capability.

## Local reflections in the FastMRZ adapter

When ordinary and geometric retries fail, the reader examines up to four plausible MRZ locations. It measures brightness and contrast in the original cells. Adjacent washed-out positions flag possible glare. A uniform white patch can also be caused by occlusion or a bad crop. A successful ordinary read skips this analysis.

The reader masks suspect cells before accepting any text. It compares two crop heights and four contrast-enhanced views. Both original readings must have the expected length. All aligned readings must agree at each accepted position and at least three must score 0.98 or higher for that character. This threshold is a heuristic. The scores have no calibrated probability interpretation. If a whole row cannot be aligned, a visible 28- or 20-character prefix can be checked separately against both original readings. The reader never infers hidden characters from a checksum.

At least two of passport number, birth date and expiry must independently pass their checks and syntax. A known composite failure vetoes the candidate. An unavailable composite check remains null. Names require visible separators. Conflicts between candidates stop recovery. The selected candidate still goes through the visual conflict rules. This path always withholds the raw MRZ, even when all seven requested fields are readable.

In `POST /extract`, `validation.quality` is null if this review was unnecessary. Otherwise `mrz_readability` indicates partial evidence (`partial`), no accepted evidence (`unreadable`) or no plausible location (`unlocated`). `glare_suspected` is true for detected patterns, false if assessed without a match and null when undecided. The response includes `retake_recommended` and a short capture suggestion. The seven-field endpoint keeps its existing JSON schema.

## Limits that matter in a demonstration

The seven-field HTTP route starts with two MRZ readings, then compares any accepted values with labeled visual text from two views. Contradictory readings suppress only the affected field. The comparison accepts matching transliterations and the matching final six digits of a full ISO date. This route preserves MRZ spelling and short dates and never uses visual text to fill an empty MRZ field. If an unfamiliar label, language or layout prevents a visual reading, a conflict may go undetected.

An unknown single-row MRZ, extended number, unknown century, unsupported language or severe skew can reduce coverage. A document marked P can also be another travel document using the passport coding convention. The output document type is a reader classification. Country values preserve readable printed codes, including specimen codes such as UTO. The implementation checks their shape and does not verify assignment against a current issuing-authority register. [ICAO Doc 9303 Part 4, §4.2.2 notes](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p4_cons_en.pdf#page=29)

Run `python -m unittest discover -s tests -p test_reliability.py -v` for examples covering the ICAO worked specimen, corrupted digits, the empty optional field, incomplete cells, transliteration, date conflicts, unconfirmed classifications and cross-zone contradictions. On the repository's fictional Kaya image, local Tesseract returned both printed MRZ rows with five passing checks. Its visual birth and expiry also use two year digits, so both ISO date fields remained null. The blank image returned an unreadable result.
