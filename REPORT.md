# ML Final Lab - Report and Evidence

Date: 2026-12-23

## 1. Goal and hard requirements

The project turns a study document into a cloze multiple-choice quiz (one word blanked),
grades the attempt, and predicts the student's level (**Fail / Average / Top**) from
7 attempt features.

| Requirement | Implementation | Evidence |
|---|---|---|
| Neural network with >= 4 hidden layers | 7 -> 64 -> 32 -> 16 -> 8 -> 3 | `data/classifier_metrics.json` (`hidden_layers: [64, 32, 16, 8]`) |
| Sigmoid hidden activations | `MLPClassifier(activation="logistic")` | `neural_network_architecture.hidden_activation = "sigmoid"` |
| Softmax output | sklearn MLP output layer | `out_activation_ == "softmax"`, saved in metrics |
| Adam optimizer | `solver="adam"` | `neural_network_architecture.optimizer = "adam"` |
| Dataset >= 5,000 entries | 6,000 simulated attempts | `data/attempts.csv` (6,000 rows) |
| Accuracy >= 95% | 98.92% test accuracy, 98.80% 5-fold CV | Section 4 below |
| Reproducible pipeline | fixed seed 42 everywhere | steps 1-7 re-run deterministically |

3,283 learnable parameters in the network (7*64+64 + 64*32+32 + 32*16+16 + 16*8+8 + 8*3+3).

## 2. Quiz generation pipeline (steps 1-3)

1. **Documents:** 5 fixed-pattern study documents (`data/docs/`) with `# Title`,
   `## Section`, paragraphs. Blank lines now separate paragraphs; the same rule is used
   by the scripts and the uploaded-document loader.
2. **Chunks:** 96 sentences (`data/chunks.csv`).
3. **Topics:** TF-IDF (`stop_words="english"`, `sublinear_tf=True`, `max_df=0.5`, `min_df=2`,
   vocabulary 140) + K-Means for K=4..10 selected by silhouette -> **K=10** (0.0438).
   Top 2 central chunks per cluster = 20 candidates (`data/question_bank.csv`).
4. **Difficulty:** complexity = 0.5 * z(word_count) + 0.5 * z(mean IDF), tiers by
   `qcut` into easy / medium / hard.
5. **Cloze questions:** drop pronoun-dependent and very short sentences (2 dropped, 18 built).
   The blank is a topic-specific **noun / technical term** (NLTK POS tagging when tagger
   data is available, offline noun-suffix / determiner heuristic otherwise).
   Distractors are 3 words from other clusters with similar IDF.
6. **Quiz selection:** ideal path picks one question per cluster to reach exactly
   **3 hard / 4 medium / 3 easy**. Fallback selects the best questions across clusters for
   the same 3/4/3 mix.
7. **Uploads:** `service/quiz_pipeline.py` mirrors steps 1-3 in memory. For documents where
   the natural tiering does not contain enough easy/medium/hard questions, the service
   re-labels tiers by complexity so that 3/4/3 is still delivered whenever at least 10 valid
   questions exist. `?seed=N` changes distractors and option order while keeping the same
   blanks/questions (useful for retakes).

Saved quiz: `data/quiz.json` (10 questions, 3 hard / 4 medium / 3 easy, all answers noun-like).

Single-document checks:

| Document | Questions | Mix (hard/medium/easy) |
|---|---|---|
| 01_intro_to_ml.md | 9 | 2 / 3 / 4 (only 9 valid questions exist) |
| 02_linear_regression.md | 10 | 3 / 4 / 3 |
| 03_classification_logistic_regression.md | 10 | 3 / 4 / 3 |
| 04_clustering_unsupervised.md | 10 | 3 / 4 / 3 |
| 05_neural_networks.md | 10 | 3 / 4 / 3 |
| 7-slide generated PDF deck | 10 | 3 / 4 / 3 |

## 3. Simulated attempts (step 4)

- 6,000 attempts, classes: Top 2,035 | Average 1,988 | Fail 1,977.
- Three ability bands (Fail 0.10-0.38, Average 0.48-0.68, Top 0.78-0.96).
- Per question: `p(correct) = sigmoid(20 * (ability - threshold))`, thresholds
  easy 0.30 / medium 0.50 / hard 0.70.
- Time: `mean = BASE_TIME[tier] + 30 * (0.6 - ability)`, BASE_TIME easy 22 / medium 32 /
  hard 45, `max(8.0, gauss(mean, 5.0))`.
- Features: `score_pct, weighted_score` (weights easy 1 / medium 2 / hard 3),
  `easy_accuracy, medium_accuracy, hard_accuracy, missed_easy, avg_time_sec`.

**Honesty note:** the labels are generated from a hidden ability parameter, so the ceiling
is near 100% and ~99% accuracy is expected. These results show the pipeline learns the
intended relation; they are not evidence about real students. Sections 5 shows real data.

## 4. Main classifier (step 5)

Setup: 80/20 stratified split (4,800 train / 1,200 test, seed 42), 7 features.
Candidates: Logistic Regression (scaled), Random Forest (300 trees, min_samples_leaf=3),
Neural Network (`MLPClassifier`, StandardScaler, alpha=0.01, max_iter=800, seed 42).

### Test set comparison

| Model | Accuracy | Macro F1 |
|---|---|---|
| Logistic Regression | 0.9858 | 0.9858 |
| Random Forest | 0.9883 | 0.9883 |
| **Neural Network (selected)** | **0.9892** | **0.9891** |

### 5-fold stratified cross-validation (all 6,000 rows)

| Model | Accuracy (mean +- std) | Macro F1 (mean +- std) |
|---|---|---|
| Logistic Regression | 0.9878 +- 0.0041 | 0.9878 +- 0.0041 |
| Random Forest | 0.9870 +- 0.0027 | 0.9870 +- 0.0027 |
| Neural Network | 0.9880 +- 0.0042 | 0.9880 +- 0.0043 |

All three models are close; the neural network is chosen because it meets the project
requirement (4 hidden layers) and has the best test accuracy/F1.

### Neural network per-class report (test set, 1,200 rows)

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Fail | 0.9874 | 0.9949 | 0.9912 | 395 |
| Average | 0.9873 | 0.9799 | 0.9836 | 398 |
| Top | 0.9926 | 0.9926 | 0.9926 | 407 |

### Confusion matrices (rows = true, columns = predicted)

Logistic Regression:

|  | Fail | Average | Top |
|---|---|---|---|
| Fail | 389 | 6 | 0 |
| Average | 4 | 391 | 3 |
| Top | 0 | 4 | 403 |

Random Forest:

|  | Fail | Average | Top |
|---|---|---|---|
| Fail | 391 | 4 | 0 |
| Average | 4 | 391 | 3 |
| Top | 0 | 3 | 404 |

Neural Network:

|  | Fail | Average | Top |
|---|---|---|---|
| Fail | 393 | 2 | 0 |
| Average | 5 | 390 | 3 |
| Top | 0 | 3 | 404 |

### Feature ablation (neural network, same train/test split)

| Feature set | Accuracy | Macro F1 |
|---|---|---|
| All 7 features | 0.9892 | 0.9891 |
| All except `avg_time_sec` | 0.9617 | 0.9614 |
| `score_pct` only | 0.9617 | 0.9614 |

Interpretation: the score features alone already reach 96.17%. The simulated time feature
adds about 2.7 percentage points. On real data the time feature would be noisier, so this
gain should not be over-claimed.

## 5. Real-data benchmarks (not used by the app)

### 5.1 UCI Student Performance (step 6)

- 1,044 real students (395 math + 649 Portuguese), UCI ID 320.
- Labels from final grade G3: Fail < 10 (230), Average 10-14 (610), Top >= 15 (204).
- Features: G1, G2, failures, absences, studytime. Split 835 / 209.
- Result: Logistic Regression and Random Forest both reach **accuracy 0.8612,
  macro F1 0.8432** (LR selected). Confusion matrix (Fail, Average, Top):
  `[[30,16,0],[5,113,4],[0,4,37]]`.
- Weak point: Fail recall is only 0.652 (46 Fail students, 16 predicted Average).
  This shows the realistic ceiling on this small dataset is around 86%.

### 5.2 OULAD (step 7, optional second benchmark)

- Open University Learning Analytics Dataset, 32,593 student-module rows
  (28,785 unique students). Target: Fail = Fail + Withdrawn (17,208),
  Average = Pass (12,361), Top = Distinction (3,024).
- Features built from real assessment submissions: weighted_score, mean_score,
  submission_rate, late_rate, avg_days_early, exam_submitted, prev_attempts,
  studied_credits, late_registration. (6,750 rows had no submissions and get zero scores.)
- 80/20 stratified split: 26,074 train / 6,519 test.

| Model | Test accuracy | Test macro F1 | 5-fold CV accuracy | CV macro F1 |
|---|---|---|---|---|
| Logistic Regression | 0.8483 | 0.7578 | 0.8477 +- 0.0030 | 0.7496 |
| **Random Forest** | **0.8825** | **0.8043** | **0.8813 +- 0.0028** | **0.8049** |

Random Forest confusion matrix (rows = true, columns = predicted):

|  | Fail | Average | Top |
|---|---|---|---|
| Fail | 3186 | 254 | 2 |
| Average | 92 | 2238 | 142 |
| Top | 0 | 276 | 329 |

Per-class F1: Fail 0.95, Average 0.85, Top 0.61 (Top recall 0.54).
Caveat: this benchmark uses end-of-module assessment features and is imbalanced; it is
reported only for discussion and is not loaded by the service.

## 6. FastAPI service and hardening

- Endpoints: `GET /health`, `GET /model/info`, `POST /documents/quiz` (multipart + optional
  `seed`), `POST /attempts`, `POST /predict`.
- `GET /model/info` returns architecture (input 7 -> 64 -> 32 -> 16 -> 8 -> 3, sigmoid hidden,
  softmax output, Adam), 3,283 parameters, training/class counts, full test metrics per model
  (accuracy, macro F1, labels, confusion matrix, per-class precision/recall/F1/support + macro
  and weighted averages), 5-fold CV, ablation, and real UCI/OULAD benchmark summaries. The
  frontend `/model` report displays all of these, including the honest simulated-data caveat.
- Upload safety: extension allow-list, 10 MB limit checked early with `UploadFile.size` (413),
  empty/invalid files (422), scanned/empty PDFs rejected with explanation, minimum-length
  rule (`document_too_short`).
- PDF/TXT parsing: multi-page PDFs are joined with page breaks; blank lines and page numbers
  split paragraphs; bullet markers are stripped; long first lines (>100 chars / >16 words)
  fall back to the filename stem as the title; headings need no terminal punctuation.
- Integrity: when `SERVICE_API_KEY` is set, `/documents/quiz`, `/attempts`, `/predict` require
  the `X-API-Key` header (401 otherwise, constant-time compare). `/health` and `/model/info`
  remain open. Run uvicorn on `127.0.0.1`.
- Consistent error JSON for every failure: `validation_error` (422 + field details),
  `http_error` (401/404...), `model_not_loaded` (503), `prediction_failed` (500),
  `internal_server_error` (500, no trace leaked), `unsupported_file_type` (415),
  `file_too_large` (413), `invalid_document` (422), `document_too_short` (422),
  `quiz_generation_failed` (422).
- Answer leakage: public `questions` only contain `question_id, difficulty, question, options`.
  `answer_key` is returned separately for Spring to store.
- Tests: **31 passed** (`python -m pytest` from `python-ai/`) covering artifact equivalence,
  quiz mix/fallback, seed retakes, MD/TXT/DOCX/PDF/slide-deck uploads, upload errors,
  grading (Top/Average/Fail/unanswered with exact feature values), validation, 404/500,
  model-not-loaded 503, and API-key enforcement.

## 7. Charts

All charts are generated by `python-ai/step8_make_charts.py` from the saved metrics JSON
files and written to the separate `python-ai/charts/` folder (data/models are untouched).

### Class distribution (main dataset)

![Class distribution](python-ai/charts/01_class_distribution.png)

### Model comparison on the test set

![Model comparison](python-ai/charts/02_model_comparison.png)

### 5-fold cross-validation (mean +- std)

![Cross-validation](python-ai/charts/03_cross_validation.png)

### Confusion matrix heatmaps (Logistic Regression, Random Forest, Neural Network)

![Confusion matrices](python-ai/charts/04_confusion_matrices.png)

### Neural Network per-class precision, recall and F1

![Per-class metrics](python-ai/charts/05_neural_network_per_class.png)

### Feature ablation

![Ablation study](python-ai/charts/06_ablation.png)

### UCI real benchmark - confusion matrix heatmap

![UCI confusion matrix](python-ai/charts/07_uci_confusion_matrix.png)

### OULAD real benchmark - results and cross-validation

![OULAD results](python-ai/charts/08_oulad_results.png)

### OULAD real benchmark - confusion matrix heatmap

![OULAD confusion matrix](python-ai/charts/09_oulad_confusion_matrix.png)

## 8. Limitations and next steps

- The 98.9% headline accuracy comes from simulated attempts; real-data numbers are 86.1%
  (UCI) and 88.2% (OULAD, Random Forest). The report should always state both.
- For real use, `time_sec` is computed server-side (`startedAt` / submit receipt) by the
  Spring backend, not trusted from the browser.
- NLTK POS tagger data could not be downloaded in this environment, so the noun filter uses
  an offline heuristic; it works on all sample docs and the slide-deck test, but unusual
  vocabulary may still produce weaker blanks.
- `01_intro_to_ml.md` yields 9 questions (not 10) because only 9 candidate sentences survive
  the self-contained-sentence and noun-blank filters; all other sample docs and the slide
  deck yield 10 with exactly 3/4/3.
- The Spring Boot backend and React frontend are now implemented and tested (see
  `PROJECT_CONTEXT.md` sections 5b and 5c). Remaining optional work is deployment hardening
  (MySQL/Postgres, refresh tokens, CI) and a git commit.
