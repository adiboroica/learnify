# TODO

## High Priority

- See how to deal with scanned PDFs, where text extraction might fail. Possible solution: Use OCR to extract text from images.
- See how to deal with scanned-and-OCR'd PDFs, math textbooks with weird heading conventions, or self-published EPUB-from-Word exports.

## Medium Priority

- Dynamically recover each model's limitations based on your current rate limits.
- Add support for AZW3. Maybe I can convert it to EPUB (there is a CLI program for converting MOBI/AZW3 -> EPUB) and then use the normal Generate Summary / Generate Quizzes flow.

## Low Priority

- Add a batch mode later as a separate feature (submit a job, come back for results). If you want a "submit and come back later" mode.
- Try other models as well (such as Gemini).
- See https://openrouter.ai/
- Make a GUI to pick which chapters to summarize
