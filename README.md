# AI Course Assistant

**English** · [简体中文](README.zh-CN.md)

Ask a question in Chinese or English, find the relevant passages in English lecture notes, and check each generated claim against the original text. The Streamlit app runs locally. You can search without a generation account.

**[Watch the demo · 1 min 51 s](docs/demo/AI_Course_Assistant_Demo_EN.mp4?raw=true)** · [English captions](docs/demo/AI_Course_Assistant_Demo_EN.srt) · [Documentation](docs/README.md)

## What happens when the notes only answer half the question?

Ask *“Which primary research methods are mentioned, and how much does each cost?”* The [demo notes](examples/rag_demo/handbook.txt) mention interviews and surveys but give no prices. The assistant names both methods, quotes the sentence, and explains why it cannot give a cost.

The recording uses three original paragraphs. The evaluation at the end uses a separate, private set of course PDFs.

| Time | Question or topic | What to look for |
| --- | --- | --- |
| 00:17 | What are the advantages and limitations of secondary data? | Two claims with quotes from the same paragraph |
| 00:47 | Which methods are mentioned, and what do they cost? | A partial answer that identifies the missing information |
| 01:08 | When is the final exam? | A search result appears, but the assistant gives no date |
| 01:28 | How well did the system work? | Retrieval results and manual review of citations |

## Run the demo on Windows

Use Python 3.12 with SQLite FTS5. **Install only [requirements-ui.txt](requirements-ui.txt) for the full app.** It includes both [vector search dependencies](requirements-vector.txt) and [base dependencies](requirements.txt). For PDF extraction and keyword search alone, use the base file. From the repository root in PowerShell, run the following commands. The setup downloads about 488 MB of model files, verifies their checksums, and builds two local indexes for the three sample paragraphs.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt
.\.venv\Scripts\python.exe scripts\download_embedding_model.py
.\.venv\Scripts\python.exe -m course_assistant prepare-demo
.\scripts\Start-StudyApp.ps1
```

1. Open [the local app](http://127.0.0.1:8501) and select **English** and **Original demo notes**.
2. Choose **Vector (Chinese & English)** and set **Passages to retrieve** to **1** to match the recording.
3. Enter `二手数据有什么优点和限制？` (“What are the benefits and limitations of secondary data?”) and select **Find evidence**. Look for `handbook.txt`, paragraph 1.
4. Optionally select **Generate from evidence**. This sends the question and retrieved passages to the selected cloud provider. Use a signed-in Codex CLI or a Gemini API key. [Provider setup and usage](docs/MODEL_PROVIDERS.md) explains the two options. Provider quotas or charges may apply. Gemini defaults to `gemini-3.8-flash`. To override it, enter an available model under **Model (optional) → Model ID** or pass `--model` to the CLI.

**Local records.** The app saves the question, retrieved passages and answer as plain JSON in `evaluation/results/ui/` for review. Git ignores this folder. If autosave fails, download the answer record before changing the question. The Codex adapter cleans up its temporary files after each run when the operating system allows it.

Press **Ctrl+C** to stop the app. To restart, run only the last command. If the port is busy, use `.\scripts\Start-StudyApp.ps1 -Port 8502` and open port 8502 instead.

If PowerShell blocks the launcher, run Streamlit directly from the same virtual environment. The server stays on this computer.

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
~~~

## How it works

| Stage | Implementation |
| --- | --- |
| Prepare | [pypdf](scripts/prepare_data.py) extracts text by page. Chunks retain the file name and PDF page number. Demo text uses paragraph numbers. |
| Retrieve | [SQLite FTS5 and BM25](course_assistant/retrieval.py) rank English keyword matches. [Multilingual E5](course_assistant/vector.py) runs locally with ONNX Runtime and ranks passages by cosine similarity. |
| Generate | [The app service](course_assistant/app_service.py) sends selected passages on request. The [prompt](prompts/rag_system.md) asks for a full answer, partial answer, or an explanation of missing evidence. |
| Check | [Citation checks](course_assistant/rag.py) verify source IDs and quoted text. The reader can compare each claim with the passage in the [interface](app.py). |

Course PDFs require explicit consent before sending passages for generation. The repository excludes private PDFs, extracted text, indexes, model weights, and individual evaluation records. See the [Chinese setup guide](README.zh-CN.md) for indexing your own PDFs. Text inside images can be missed because the pipeline has no OCR.

## Evaluation

**Retrieval.** I reviewed 20 questions against three PDFs (138 pages, 125 passages). For each answerable question, I measured the fraction of its reference pages found among the first five distinct results, then averaged across questions. Four questions with no reference answer were excluded from this metric.

| Macro Page Recall@5 | Keyword | Vector |
| --- | ---: | ---: |
| Development · 13 answerable questions | 76.92% | 96.15% |
| Held-out test · 3 answerable questions | 100% | 83.33% |

All three answerable test questions were in English. On one question, vector search found one of two required pages and keyword search found both. This small sample cannot establish which method performs better in general. [Retrieval report](docs/EVALUATION_REPORT.md)

**Answer quality.** I manually reviewed six course responses containing ten claims. All ten had traceable quotes. I judged nine claims correct and five fully supported by their quotes. Two responses covered the entire question. Three of the four responses that needed a caveat handled the gap appropriately. The questions included repeats, so these counts cannot estimate overall accuracy. [Review criteria](docs/QUALITY_REVIEW.md)

**A failure that changed the prompt.** One answer used a quote about competitive analysis to explain the broader purpose of environmental scanning. The quote matched the source, but its scope was too narrow. After I revised the instructions and reran the same question with the same evidence, the assistant gave a partial answer and explained the gap. That retest covers one known failure.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The [test suite](tests/) uses synthetic documents and mocked provider calls. It covers retrieval, citation checks, provider errors, and Streamlit interactions. With the UI dependencies installed, expect `OK` with no skipped tests. No private notes, model download, or API key are required for these tests.

## License

The [MIT License](LICENSE) covers the project code only. The [demo video, narration, and captions](docs/demo/README.md) remain under the author's copyright. Third-party libraries and model weights retain their own licenses.
