# Seven-field HTTP benchmark

This directory reproduces the original API experiment. It covers given names, surname, passport number, nationality, date of birth, sex and expiry. Reference values are the printed MRZ spellings. Dates use YYMMDD. The German issuing code D<< becomes D after removing filler characters. The new evidence-aware service has a different response and its own [benchmark protocol](../docs/BENCHMARK_METHODOLOGY.md).

## Source images and labels

| File | Source and condition |
| --- | --- |
| [de-2005.jpg](samples/de-2005.jpg) | German Interior Ministry's official 2005 Erika Mustermann specimen. All seven fields visible. [Source and rights](https://commons.wikimedia.org/wiki/File:Mustermann_Reisepass_2005.jpg) |
| [de-2017.jpg](samples/de-2017.jpg) | A second official design with the same fictional identity. [Source and rights](https://commons.wikimedia.org/wiki/File:Mustermann_Reisepass_2017.jpg) |
| [kaya.png](samples/kaya.png), [demir.png](samples/demir.png) | Invented clean records, the latter with two given names. |
| [demir-blur.jpg](samples/demir-blur.jpg) | Half resolution, 0.65 px Gaussian blur and JPEG compression. All seven fields remain visible. |
| [kaya-names-hidden.png](samples/kaya-names-hidden.png) | Names covered in both printed zones, leaving five readable fields. |
| [kaya-visual-zone.png](samples/kaya-visual-zone.png) | Only the MRZ is covered. All seven visual fields remain eligible. |
| [blank.png](samples/blank.png) | Negative control with seven expected nulls. |
| [fin.png](holdout/samples/fin.png) | Finnish government specimen published via PRADO. The original project set aside this image until the reader was fixed. [Source and rights](https://commons.wikimedia.org/wiki/File:FINpassportbiodatapage.png) |

Commons attributes the two German JPEGs to the German government and marks those files public domain in Germany. Its Finnish file page marks the specimen public domain in Finland. The respective pages provide attribution and jurisdiction-specific terms. The two Mustermann designs share an identity. The original annotations were transcribed from the specimen images, with synthetic values taken from their generating records. [Development labels](labels.json) · [Finnish labels](holdout/labels.json)

| File | Original SHA-256 |
| --- | --- |
| de-2005.jpg | `56f7b482d22386e0a5d3bbdd68e2ed41ae531a6dee692ed078f169719471221d` |
| de-2017.jpg | `10cac226b35d00337bef6725481f91b7c3127b4d7b0901194b26904a1a162f85` |
| fin.png | `3509fa5c0a09d93a889ac2f3f8173b42857227b95a6414fd04fe322afcbaea20` |

The historical synthetic images can be regenerated with `python -m evaluation.generate_samples`. They were rendered using Windows Consolas. A different monospace font supplied via `--font` changes pixels and can change OCR results.

## Recorded results

| Set | Correct returns / readable | Wrong non-null | Missed readable | Filled hidden or absent |
| --- | ---: | ---: | ---: | ---: |
| Development, 8 images | 36/47 | 0 | 11 | 0/9 |
| Finnish specimen, 1 image | 7/7 | 0 | 0 | No hidden fields |

The 56 development decisions included 47 readable fields and nine hidden or absent fields. Precision divides correct returns by all non-null returns. Readable recall divides correct returns by readable fields. Readable coverage counts all returns on readable fields, including mistakes, over readable fields. Unsafe fill rate counts returns on hidden/absent fields over those fields. A zero denominator produces null. The MRZ-only reader missed seven visible fields on the image with a covered MRZ, two dates on the blurred image, nationality on the 2005 specimen and the number on the 2017 specimen. One held-out document gives little information about other issuers or phone captures. [Development report](results.json) · [Finnish report](holdout/results.json)

The historical run used Windows, Python 3.13.1, Pillow 12.3.0 and Tesseract 5.4.0.20240606. The English weight digest was `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`. To compare current behavior, start the local service and use a separate result path.

```powershell
python -m evaluation.measure --url http://127.0.0.1:8000/v1/passports/extract --output results/repeat-legacy-dev.json
python -m evaluation.measure --url http://127.0.0.1:8000/v1/passports/extract --labels evaluation/holdout/labels.json --output results/repeat-legacy-finland.json
```

The HTTP run checks the complete service, including the visual conflict check. Omitting `--url` measures the MRZ reader alone. With the visual check enabled, all nine original HTTP predictions still matched the saved responses. An additional conflicting-number control is shown in the [demo](../README.md). It is outside the original denominators.
