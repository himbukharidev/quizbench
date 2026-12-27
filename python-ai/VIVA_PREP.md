# ML Viva Preparation — Quizbench (`python-ai`)

This is the single study guide for the ML viva. Every number below was checked against the
current files in `python-ai/data/` and the current code in `python-ai/service/` and
`python-ai/step*.py`.

> **Use current numbers only.** Older notes claimed 6,000 attempts and 98.9% accuracy. Those
> notes were stale and have been removed. The current dataset has **10,000 attempts**, and the
> current neural network gets **90.30% test accuracy**. Do not quote the old figures.

**Contents:** [1. Pitch](#1-the-60-second-pitch) · [2. File Map](#2-file-map) ·
[3. Quiz Generation](#3-ml-task-1--quiz-generation-unsupervised) ·
[4. Student Classifier](#4-ml-task-2--student-classifier-main-supervised-model) ·
[5. Career Recommender](#5-ml-task-3--career-recommender-910-class-model) ·
[6. Cheat Sheet](#6-key-numbers-cheat-sheet) · [7. Q&A Bank](#7-viva-qa-bank) ·
[8. Common Traps](#8-common-traps-do-not-say-these) · [9. Run and Demo](#9-how-to-run-and-demo)

---

## 1. The 60-Second Pitch

Quizbench is a study helper with three ML parts.

1. **Quiz generation (unsupervised NLP).** A student uploads a PDF/DOCX/MD/TXT document. The
   app splits it into chunks, groups chunks with **TF-IDF + K-Means**, picks important chunks,
   and turns sentences into **fill-in-the-blank (cloze) MCQs**. It aims for 10 questions in a
   **3 hard / 4 medium / 3 easy** mix.
2. **Student level prediction (supervised classification).** After the quiz, the server builds
   **7 features** from the attempt and a **neural network with 4 hidden layers**
   (`7 -> 64 -> 32 -> 16 -> 8 -> 3`) predicts **Fail / Average / Top**.
3. **Career recommendation (supervised 910-class classification).** The student selects
   interests, skills, abilities, subjects, tech areas and optional software tools. A second
   **MLP** (`187 -> 128 -> 64 -> 910`) returns the **top 5 matching O*NET occupations**, with
   simple rule-based explanations.

**System split:** React frontend -> Spring Boot backend (login, saving, timing, grading flow)
-> Python FastAPI service (`python-ai`), which owns all ML work.

**Honest headline:** both models are trained on **simulated/synthetic data**, not real student
records. Results show the pipeline works, not real-world learning or career outcomes.

---

## 2. File Map

| File | What it does |
|---|---|
| `service/document_loader.py` | Read `.pdf`, `.docx`, `.md`, `.markdown`, `.txt` into title + paragraphs |
| `step1_chunk_documents.py` | Sentence splitting helper |
| `step2_cluster_questions.py` | `chunk_complexity()` = length + IDF complexity score |
| `step3_generate_quiz.py` | Cloze question builder + quiz selector (3/4/3 mix) |
| `service/quiz_pipeline.py` | Runs steps 1-3 in memory for uploaded documents |
| `service/attempts.py` | Grades answers and builds the 7 student features |
| `step5_train_classifier.py` | Trains LR, RF and NN; saves metrics + model |
| `service/career.py` | O*NET preprocessing, synthetic profiles, MLP bundle + inference |
| `step9_train_career_model.py` | Trains and saves the career MLP |
| `service/main.py` | FastAPI endpoints, validation, API key, uniform errors |
| `data/attempts.csv` | 10,000 simulated quiz attempts (student classifier dataset) |
| `data/classifier_metrics.json` | Current LR/RF/NN test, CV and ablation results |
| `models/student_classifier.joblib` | Saved student classifier bundle |
| `data/career_metrics.json` | Current career model data, architecture and results |
| `models/career_recommender.joblib` | Saved career model bundle |
| `*.csv` (repo `python-ai` root) | 6 O*NET 31.1 source files (do not change them) |
| `tests/` | 41 pytest tests |
| `charts/` | 6 PNG charts rebuilt from metrics JSON by `step8_make_charts.py` |
| `data/docs/02_linear_regression.md` | Sample document used for quiz tests/demo |

**Retrain commands (from `python-ai/`):**

```
py step5_train_classifier.py
py step9_train_career_model.py
py step8_make_charts.py
```

---

## 3. ML Task 1 — Quiz Generation (Unsupervised)

### 3.1 Flow

```
upload -> text extraction -> title + paragraphs -> sentence chunks
       -> TF-IDF vectors -> drop near-duplicates -> K-Means (K by silhouette)
       -> pick central chunks -> complexity tiers -> cloze MCQs
       -> select 10 questions (3 hard / 4 medium / 3 easy)
```

### 3.2 Step details

1. **Load document.** Allowed: `.pdf`, `.docx`, `.md`, `.markdown`, `.txt`; max **10 MB**.
   PDFs/DOCX/TXT are converted into simple markdown-like text, then parsed into a title and
   `(section, paragraph)` pairs. A scanned/image-only PDF has no extractable text ->
   `invalid_document` error.
2. **Chunk.** Split sentences with the regex `(?<=[.!?])\s+`. Keep sentences with at least
   **6 words**, pair consecutive sentences (`0+1`, `2+3`, ...), and keep a chunk only if it has
   at least **10 words**. Result: small self-contained passages.
3. **Vectorise (for clustering).** `TfidfVectorizer(stop_words="english", sublinear_tf=True,
   ngram_range=(1, 2), max_df=0.55, min_df=2, strip_accents="unicode", token_pattern=...)`.
   - `max_df=0.55`: a word/bigram present in more than 55% of chunks is too common -> ignore.
   - `min_df=2`: a term must appear in at least 2 chunks.
   - `ngram_range=(1, 2)`: unigrams + bigrams keep a little word-order information.
4. **Near-duplicate filter.** Compute cosine similarity between chunks; drop a chunk if its
   similarity to an already-kept chunk is `>= 0.92`.
5. **Short-document guards.** Need at least **8 chunks** (`MIN_CHUNKS`). K-Means range is
   **K = 4 .. min(10, floor(n_chunks / 2))**. If a document has too little repeated vocabulary
   (`X.shape[1] < 4`), return `quiz_generation_failed`; if too short, `document_too_short`.
6. **Pick K by silhouette score.** For each K, fit `KMeans(n_clusters=K, random_state=42,
   n_init=10)`. Keep only K values where every cluster has at least **2** chunks. Among those,
   choose the highest `silhouette_score` (ties -> smaller K). Silhouette = how much closer a
   point is to its own cluster than to the next closest cluster; range -1 to +1, higher is better.
7. **Centrality.** Fit K-Means with the best K. For each chunk, centrality = cosine similarity
   between the chunk vector and its cluster centroid. High centrality = chunk is a typical,
   representative chunk for that topic.
8. **Candidate chunks.** Take the top **2** most central chunks from every cluster.
9. **Difficulty tiers.**
   - A separate unigram TF-IDF word list (`build_idf`) gives each word an IDF value.
   - For each candidate chunk:
     `complexity = 0.5 * z(word_count) + 0.5 * z(mean IDF of its known words)`
     where `z` is the standard-score normalisation.
   - Split candidates into 3 ranked groups with `qcut`: **easy / medium / hard**.
   - Intuition: longer chunks and rarer vocabulary are treated as harder.
10. **Cluster keywords.** For each cluster, the 12 highest-weight terms in its centroid are its
    topic terms (`TOP_CLUSTER_TERMS = 12`).
11. **Build a cloze question (`build_question`).**
    - Reject sentences that are not self-contained: < 10 words, first word is a referential
      word (`it`, `this`, `they`, ...), or phrases like "see", "refer", "as shown", or a short
      sentence mentioning "slide 4", "chapter 2", "figure 3", etc.
    - Choose the blank word: lowercase letters only, length >= 4, appears in the chunk's IDF
      vocabulary, and appears **once** in the chunk.
    - Prefer words that look noun-like using an offline suffix/context heuristic (no NLTK or
      external tagger); if any exist, restrict to them.
    - Prefer cluster topic terms if any exist. Then pick highest IDF, then longest word.
    - Replace the first occurrence with `_____`.
    - Pick **3 distractors**: lowercase words length >= 4, not already in the sentence, not
      cluster topic terms, not in `NOT_DISTRACTORS` (generic verbs/metadata), and no shared
      4-letter prefix with the answer. Prefer words from the cluster topic pool; if fewer than 3
      exist, use the whole document vocabulary. Sort by closest IDF to the answer, keep the 15
      closest, randomly sample 3. Shuffle answer + 3 distractors.
    - `?seed=N` changes only this RNG (distractors and option order). Selection of chunks and
      questions stays deterministic.
12. **Select the quiz (`select_quiz`).**
    - Target: **10 questions**, `TARGET_MIX = {hard: 3, medium: 4, easy: 3}`.
    - For each cluster, keep the most central question for each tier.
    - First try a small dynamic-programming search: pick exactly one question per cluster to
      reach exactly 3 hard / 4 medium / 3 easy. This spreads questions across topics.
    - If exact target counts are not possible, fall back to the top-centrality questions per
      tier, then fill remaining slots by centrality.
    - In the uploaded-document pipeline, if at least 10 valid questions exist but the mix is
      not 3/4/3, all questions are re-ranked by `complexity`: lowest 3 -> easy, highest 3 ->
      hard, the rest -> medium; the selection is retried. A shorter final quiz is allowed if
      fewer than 10 valid questions exist.
13. **Response.** Browser-safe `questions` (id, difficulty, text, 4 options) plus
    `answer_key` (`correct_index`, `answer`, `source_text`) and `difficulty_mix`. Spring must
    keep `answer_key` server-side and never send it to the browser.

### 3.3 Why this design?

- **No external LLM or paid API.** Everything is local, reproducible and free.
- **Extractive, not generative.** Questions come straight from the student's document, so
  answers are grounded in the source and less likely to be hallucinated.
- **K-Means selects topics, not random sentences.** Central chunks cover the main ideas of
  each cluster.
- **TF-IDF** rewards words that are frequent in one chunk but rare in the whole document.

### 3.4 Limits to admit

- Bag-of-words/TF-IDF ignores deep meaning, negation and long-range context.
- K-Means assumes roughly spherical clusters and needs K chosen from a fixed range.
- Noun detection is a heuristic, not a real POS tagger.
- Scanned PDFs (images) are not OCR'd.
- Question quality depends on document formatting and sentence quality.
- Cloze MCQs test recognition of a removed keyword, not deep reasoning.

**Numbers to remember:** `QUIZ_SIZE=10`, mix `3 hard / 4 medium / 3 easy`, `MIN_CHUNKS=8`,
`K_RANGE=4..10`, `CANDIDATES_PER_CLUSTER=2`, `TOP_CLUSTER_TERMS=12`, duplicate cosine
threshold `0.92`, `RANDOM_SEED=42`.

---

## 4. ML Task 2 — Student Classifier (Main Supervised Model)

### 4.1 Problem and dataset

- **Task:** given one quiz attempt, predict student level: **Fail, Average, Top** (3 classes).
- **File:** `data/attempts.csv` — **10,000 simulated attempts**, **7 numeric features**,
  1 label column (`label`).
- **Class balance:** Fail 3,333 / Average 3,333 / Top 3,334 (almost exactly balanced).
- **Split:** stratified 80/20 with seed 42 -> **8,000 train / 2,000 test**.
- **Important honesty:** labels come from a simulated hidden ability, not real students. The
  dataset generator script is not in this repo copy; treat `attempts.csv` as the fixed dataset
  for training/evaluation.

### 4.2 The 7 features (`service/attempts.py`)

| Feature | Formula / meaning |
|---|---|
| `score_pct` | `100 * correct_count / total_questions` |
| `weighted_score` | weighted correct / weighted total, easy=1, medium=2, hard=3 |
| `easy_accuracy` | correct easy / total easy (0 if none) |
| `medium_accuracy` | correct medium / total medium (0 if none) |
| `hard_accuracy` | correct hard / total hard (0 if none) |
| `missed_easy` | number of easy questions answered wrong |
| `avg_time_sec` | mean time per question, rounded 2 decimals, minimum 0.01 |

Why these features?
- `weighted_score` rewards correct answers on harder questions.
- The three tier accuracies describe **where** the student struggles.
- `missed_easy` flags careless mistakes on basic questions.
- `avg_time_sec` gives a speed/behaviour signal.
- Timing must be computed **server-side by Spring** from served/received timestamps, never
  trusted from the browser. The answer key never reaches the browser.

### 4.3 Model candidates and training setup

All models use seed 42 on the same split.

| Model | Details |
|---|---|
| Logistic Regression | `StandardScaler` + `LogisticRegression(max_iter=1000)`, linear baseline |
| Random Forest | 300 trees, `min_samples_leaf=3`, no scaler needed |
| Neural Network | `StandardScaler` + `MLPClassifier` (sklearn) |

**Student neural network architecture and training:**

```
input (7)
  -> Dense 64, sigmoid
  -> Dense 32, sigmoid
  -> Dense 16, sigmoid
  -> Dense 8,  sigmoid
  -> Dense 3,  softmax  (Fail, Average, Top)
```

- Hidden activation: **sigmoid** (`MLPClassifier(activation="logistic")`).
- Output activation: **softmax**.
- Loss: **log loss / cross-entropy** (default for `MLPClassifier` with `out_activation_`).
- Optimizer: **Adam**.
- L2 regularisation: `alpha = 0.01`.
- Max epochs/passes: `max_iter = 800`, seed 42.
- Typical `MLPClassifier` settings: `batch_size="auto"` (min(200, n)), `learning_rate_init=0.001`.
- **Parameter count = 3,283**:

```
layer 1: 7*64 + 64   = 512
layer 2: 64*32 + 32  = 2,080
layer 3: 32*16 + 16  = 528
layer 4: 16*8 + 8    = 136
output:  8*3 + 3     = 27
total                 = 3,283
```

**Why StandardScaler inside a Pipeline?** Features live on very different scales
(`score_pct` 0-100, accuracies 0-1, time in seconds). Neural networks and logistic regression
are sensitive to scale. Putting the scaler inside the pipeline means it is fitted **only on the
training fold** during CV, preventing data leakage. Random Forest splits on thresholds and does
not need scaling.

### 4.4 Evaluation protocol

- Single hold-out test set: 2,000 attempts (stratified 20%).
- **5-fold StratifiedKFold** on all 10,000 attempts (shuffle, seed 42) to check stability for
  every model.
- Metrics: accuracy and **macro F1** (the unweighted average of class-wise F1 scores). Macro F1
  treats Fail, Average and Top equally, which is standard when all classes matter equally.
- The class order in reports is `["Fail", "Average", "Top"]`.

### 4.5 Current results (`data/classifier_metrics.json`)

| Model | Test accuracy | Test macro F1 | 5-fold CV accuracy | 5-fold CV macro F1 |
|---|---:|---:|---:|---:|
| Logistic Regression | **90.35%** | **90.45%** | 89.91% ± 0.31% | 90.01% ± 0.29% |
| Random Forest | 90.00% | 90.12% | 89.54% ± 0.33% | 89.64% ± 0.32% |
| Neural Network | **90.30%** | **90.40%** | 89.86% ± 0.32% | 89.97% ± 0.32% |

- **Selected model:** Neural Network (saved in `models/student_classifier.joblib`; the app
  always loads it).
- All three models are almost tied (within ~0.35 percentage points). Logistic Regression is
  actually 0.05 points higher than NN on this test split. The NN is selected because the
  project requires a **deep neural network** and it performs essentially the same; do not claim
  the NN clearly beats the simple models.
- CV standard deviation around 0.3% means results are stable across data folds.

### 4.6 Neural network test confusion matrix

Rows = true class, columns = predicted class, order `[Fail, Average, Top]`:

| True \ Pred | Fail | Average | Top | Total |
|---|---:|---:|---:|---:|
| Fail | 611 | 55 | 0 | 666 |
| Average | 33 | 603 | 31 | 667 |
| Top | 0 | 75 | 592 | 667 |

Per-class test scores (Neural Network):

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Fail | 94.88% | 91.74% | 93.28% | 666 |
| Average | 82.26% | 90.40% | 86.14% | 667 |
| Top | 95.02% | 88.76% | 91.78% | 667 |

**How to read this:**
- Average is the hardest class to get right precisely: precision 82.26%, F1 86.14%, because
  borderline students get predicted as Average (55 Fail -> Average, 75 Top -> Average).
- Fail and Top have high precision (>94%), but Top recall is 88.76% (75 Top attempts predicted
  as Average).
- There are **zero Fail <-> Top errors**: mistakes only happen between neighbouring classes.
  That fits the idea of three ordered levels.
- Support is 666-667 per class because the test split is roughly balanced.

### 4.7 Ablation study (same NN, same split)

| Features used | Accuracy | Macro F1 |
|---|---:|---:|
| All 7 features | 90.30% | 90.40% |
| Without `avg_time_sec` (6 features) | 90.25% | 90.35% |
| `score_pct` only (1 feature) | 90.40% | 90.51% |

**Interpretation (be honest):**
- Removing average time changes accuracy by only 0.05 points -> time gives almost no measurable
  benefit on this dataset.
- `score_pct` alone matches the full model. The other features do not add accuracy here; the
  synthetic labels seem mostly determined by overall score plus noise.
- Ablation does not prove which feature "causes" the grade; it only shows how much each adds
  on this fixed split/data.

### 4.8 Inference flow and errors

- `POST /attempts`: receives answers (question id, selected option, difficulty, time), grades
  them, builds the 7 features, predicts label + class probabilities.
- `POST /predict`: sends the 7 features directly (validated with Pydantic ranges:
  `score_pct` 0-100, accuracies 0-1, `missed_easy` 0-10, `avg_time_sec` > 0 up to 3600,
  unknown fields forbidden).
- If model bundle is missing at startup -> HTTP 503 `model_not_loaded`.
- If prediction crashes -> generic HTTP 500 `prediction_failed`; internal exception details are
  not leaked to the caller.
- `GET /model/info` returns architecture, feature list, test metrics, CV and ablation from the
  metrics JSON.

### 4.9 Limits to admit

- Simulated data only; 90.30% does not mean 90.30% on real students.
- Balanced synthetic classes; real attempts will likely be imbalanced and harder.
- Labels come from a hidden simulated ability with noise; this may explain the ~90% ceiling.
- The model predicts a coarse level from one attempt; no history, no question text, no topic
  knowledge.
- Neural net and Logistic Regression are basically tied; a simple linear model may be easier
  to explain and cheaper in production.

---

## 5. ML Task 3 — Career Recommender (910-Class Model)

### 5.1 Problem and O*NET data

- **Task:** map a student's selected profile (interests, skills, abilities, subjects,
  technology areas, software tools) to the **top 5 of 910 O*NET occupations**.
- **Source:** O*NET 31.1, 6 CSV files kept in `python-ai/` root:
  `occupation_data.csv`, `essential_skills.csv`, `transferable_skills.csv`, `abilities.csv`,
  `career_interest_types.csv`, `software_skills.csv`. These files are not modified.
- `occupation_data.csv` has 1,016 occupation rows. An occupation is **supported** only if it
  appears in all six source tables with the required fields -> **910 supported occupations**
  are used consistently for features, model classes and UI options.
- 31,194 software rows belong to supported occupations (after cleaning).

### 5.2 Feature vector — 187 features per occupation

| Group | Count | How it is built |
|---|---:|---|
| Skills | 35 | 10 Essential + 25 Transferable; O*NET importance divided by 5 (range 0-1); suppressed/not-relevant treated as 0; clipped to 0-1 |
| Abilities | 52 | 21 Cognitive, 10 Psychomotor, 9 Physical, 12 Sensory; importance divided by 5, range 0-1 |
| Interests | 6 | RIASEC: Realistic, Investigative, Artistic, Social, Enterprising, Conventional; O*NET interest score divided by 7 (range 0-1) |
| Subjects | 8 | Hand-made school-subject composites; each is the mean of related O*NET signals (essential/transferable skills, abilities, interests) |
| Tech areas | 9 | 8 category groups + "General & Other Software"; proportion of an occupation's listed software entries in each area (row sums to 1) |
| Software tools | 77 | Curated list of tools; 1 if the tool appears in the occupation's software list, else 0 |

Total: `35 + 52 + 6 + 8 + 9 + 77 = 187` features.

Notes:
- Subject features and technology-area shares are **engineered composites**, not raw O*NET
  columns. This adds interpretable features but is a design choice.
- Related software shown in the UI: up to 6 tools per occupation, ranked by software category
  count in that occupation, hot-technology flag, global tool frequency, then name.
- Validation ensures no missing metadata and clear errors if the O*NET data is incomplete.

### 5.3 Synthetic career training data

Why synthetic? O*NET describes occupations, not students. There is no real labelled dataset of
student profiles -> occupation codes in this project, so the script samples synthetic student
profiles from each occupation's O*NET profile and uses the occupation code as the label.
These are **not real students or real career outcomes**.

**Generation (`generate_synthetic_profiles`, seed 42):**

- **64 profiles per occupation** x 910 occupations = **58,240 profiles** x 187 features.
- For each profile, one occupation is used as its base.
- Groups sampled **without replacement** with probability proportional to
  `(O*NET value + 0.02) ** 2.5`, so stronger O*NET features are more likely to be selected:
  - skills: 5-9 selected
  - abilities: 5-9 selected
  - interests: 2-3 selected
  - subjects: 2-4 selected
  - tech areas: 1-3 selected (flatter weights: `(value + 0.005) ** 1.0`)
  - software tools: skipped 20% of the time; otherwise 2-7 tools, with ~90% drawn from tools
    the occupation actually lists and the rest random from the 77 tools.
- Stored as a **binary presence vector** (1.0 selected, 0.0 not selected).

**Split:** stratified 80/20 by occupation code, seed 42 -> **46,592 train / 11,648 test**.
All 910 occupations appear in both splits, with **0 duplicate rows across splits**.

Why keep every occupation in both splits? Softmax is a **closed-set classifier**: it can only
output one of the classes seen in training. If an occupation were held out completely, the
model could not predict it. So the split tests: "given a new simulated profile for an
occupation I trained on, can I recover that occupation?" It does **not** test generalisation
to completely unseen occupations.

### 5.4 Career model architecture and training

```
input (187)
  -> StandardScaler
  -> Dense 128, ReLU
  -> Dense 64, ReLU
  -> Dense 910, softmax
```

- Model: sklearn `MLPClassifier`, loss `log_loss` (cross-entropy).
- Optimizer: Adam; L2 `alpha = 0.02`; seed 42.
- `max_iter = 60`, `early_stopping = True`, `validation_fraction = 0.1`,
  `n_iter_no_change = 5`.
- Stopped after **20 iterations**; training took **70.06 seconds**.
- Total parameters: **91,470**:

```
187*128 + 128 = 24,064
128*64  + 64  =  8,256
64*910  + 910 = 59,150
total            = 91,470
```

- **Why ReLU here but sigmoid in the student model?** ReLU does not saturate for positive
  values and trains faster for a 187-input, 910-output network. The student model uses sigmoid
  because the project's architecture requirement was sigmoid hidden units. Both output softmax
  because both are multi-class problems.
- **Why StandardScaler?** Some features are proportions/shares (0-1), while binary indicators
  are 0/1; scaling makes optimisation easier for Adam.

### 5.5 Current results (`data/career_metrics.json`)

| Metric | Value |
|---|---:|
| Top-1 accuracy | **22.53%** |
| Top-5 accuracy | **47.04%** |
| Macro F1 | **21.67%** |
| Best internal validation score | 23.61% |

Context:
- Random guessing baseline: top-1 = 1/910 ≈ **0.11%**; top-5 = 5/910 ≈ **0.55%**. The model is
  far above random, but far from perfect.
- Do not compare 22.53% directly with the student classifier's 90.30%: 910 fine-grained,
  overlapping occupations are much harder than 3 coarse classes.
- Top-5 (47.04%) is the more useful number for recommendations: it shows the right occupation is
  in the shortlist about half the time on synthetic test profiles.
- This is a single stratified hold-out, not 5-fold CV. Internal early stopping uses 10% of the
  training data as validation.

### 5.6 Inference and explanation

**`GET /career/options`** returns options grouped into interests, skills (with category),
abilities (with category), subjects, tech areas and software tools, plus
`occupation_count = 910` and `score_note`. Requires `X-API-Key` when `SERVICE_API_KEY` is set.

**`POST /career/recommend`** body groups:

- Required (non-empty): `interests` (max 6), `skills` (max 35), `abilities` (max 52),
  `subjects` (max 8), `tech_areas` (max 9).
- Optional: `software_tools` (max 77).
- Reject unknown values, wrong types, extra fields; remove duplicates before use. Missing
  required groups or unknown values -> HTTP 422 `validation_error` with field details.
- Model missing -> HTTP 503 `career_model_not_loaded`.
- Prediction failure -> HTTP 500 `career_prediction_failed` with a generic message.

**Scoring:**
1. Build a 187-length binary vector: 1.0 for each selected option.
2. Model outputs softmax probabilities over 910 occupations.
3. Sort probabilities descending, take **top 5**; return each with score rounded to 4 decimals.

**Explanation fields (not model internals):**
- `matching_skills`: selected skills where this occupation's value >= **0.6**, sorted by value,
  max 6.
- `skills_to_improve`: unselected skills where the occupation's value >= **0.6**, max 5.
- `relevant_abilities`: top 5 abilities by O*NET value.
- `matching_abilities`: selected abilities with value >= **0.6**, max 6.
- `matching_interests`: selected interests with value >= **0.6**.
- `matching_subjects`: selected subjects with value >= **0.55**.
- `related_software`: up to 6 tools ranked from O*NET software rows.
- `explanation`: template text joining matched clauses (e.g. "matches your selected skills
  (Python, ...)"), plus "Skills to build: ..." from top 3 `skills_to_improve`. If no matches,
  it says the model ranked this occupation highest with no strong direct overlap.

**What the score means:** the softmax output for the selected profile across the 910 classes.
It measures **profile similarity**, not chance of success, employment or salary. Always repeat
this honesty point in the viva.

**Demo-check facts from tests:** a software profile's top occupation code starts with `15-`
(computer/math family), a nurse profile ranks in families `29/31`, a design profile in `27`;
profiles without software tools are allowed and still return 5 recommendations.

### 5.7 Limits and improvements

- Synthetic profiles are generated by a simple sampling rule, so they may be easier than real
  students and may contain artificial labels.
- Only 910 known occupations; no unseen class prediction.
- No real student data, no salary/job-market data, no user history.
- Explanation is rule-based post-hoc text; it is grounded in O*NET values but is not SHAP or
  attention and does not fully explain the MLP.
- Similar occupations naturally overlap -> lower top-1 accuracy is expected.
- Improvements: real anonymised profile/outcome data, cosine-similarity baseline,
  embeddings/ranking loss, calibration, richer features, evaluation on held-out occupations
  (with a non-closed-set method).

---

## 6. Key Numbers Cheat Sheet

### Student classifier
| Item | Value |
|---|---|
| Dataset size | 10,000 simulated attempts (8,000 train / 2,000 test) |
| Classes | Fail 3,333 / Average 3,333 / Top 3,334 |
| Features | 7 |
| Hidden layers | `[64, 32, 16, 8]` |
| Activations | sigmoid hidden, softmax output |
| Optimizer / regularisation | Adam, alpha 0.01, max_iter 800 |
| Parameters | 3,283 |
| NN test accuracy / macro F1 | 90.30% / 90.40% |
| NN 5-fold CV | 89.86% ± 0.32% accuracy, 89.97% ± 0.32% macro F1 |
| LR test | 90.35% / 90.45% |
| RF test | 90.00% / 90.12% |
| NN confusion (test) | `[[611,55,0],[33,603,31],[0,75,592]]` |
| Ablation | all 7: 90.30%; no time: 90.25%; score only: 90.40% |

### Quiz pipeline
| Item | Value |
|---|---|
| Quiz size | 10 |
| Difficulty mix | 3 hard, 4 medium, 3 easy |
| Minimum chunks | 8 |
| K range | 4..min(10, floor(chunks/2)) |
| Candidates per cluster | 2 |
| Cluster top terms | 12 |
| Duplicate threshold | cosine >= 0.92 |
| Complexity | 0.5*z(word_count) + 0.5*z(mean IDF) |
| Seed | 42 |

### Career recommender
| Item | Value |
|---|---|
| O*NET version | 31.1 |
| Occupation rows / supported | 1,016 / 910 |
| Features | 187 (35 skills, 52 abilities, 6 interests, 8 subjects, 9 tech areas, 77 tools) |
| Synthetic profiles | 58,240 (64 per occupation) |
| Train / test | 46,592 / 11,648 (all 910 classes in both, 0 duplicates) |
| Architecture | 187 -> 128 ReLU -> 64 ReLU -> 910 softmax |
| Parameters | 91,470 |
| Optimizer / L2 | Adam, alpha 0.02, early stopping (10% val, patience 5) |
| Iterations / time | 20 / 70.06 s |
| Results | top-1 22.53%, top-5 47.04%, macro F1 21.67% |
| Match thresholds | skills/abilities/interests 0.6, subjects 0.55 |
| Output | top 5 occupations + explanations + score note |

### Verification
- Python: **41 pytest tests** (collected; last full run 41 passed).
- Spring Boot: **20 tests** (3 JSON + 8 integration + 9 career integration; surefire shows 0
  failures/errors).
- Frontend: `npm run typecheck` and `npm run build` passed in the last verification.

---

## 7. Viva Q&A Bank

### A. ML fundamentals

**Q1. What is machine learning?**
Software that learns patterns from data instead of being explicitly programmed with rules.
Example: our student model learns from 10,000 attempt feature rows to predict a class.

**Q2. What types of ML appear in this project?**
Unsupervised: TF-IDF + K-Means for topic grouping. Supervised classification: Fail/Average/Top
student model and 910-occupation career model. No reinforcement learning.

**Q3. Supervised vs unsupervised learning?**
Supervised has input features and known labels during training (student level, occupation
code). Unsupervised has no labels and finds structure (K-Means groups chunks).

**Q4. What are features, labels and examples?**
One example = one row (one attempt/profile). Features = input numbers (e.g., `score_pct`).
Label = target (e.g., `Top` or an occupation code).

**Q5. What is overfitting and underfitting?**
Overfitting: low training error, poor generalisation -> memorises noise. Underfitting: too
simple, misses patterns. We reduce overfitting with train/test splits, CV, L2 (`alpha`) and
early stopping. We cannot remove it fully with synthetic data.

**Q6. How do you know the model generalises?**
We keep a 20% test set untouched, use 5-fold cross-validation, and see very small fold
variation (std ~0.3%). For career, we evaluate on an independent 20% synthetic profile split.
But this only measures generalisation to the same synthetic distribution.

**Q7. Why stratified splits?**
Stratification keeps the same class proportions in train and test. Student classes are balanced
and remain ~equal; career split keeps all 910 occupations represented in both sides.

**Q8. Why seed 42 everywhere?**
Reproducibility: same data split, same K-Means initialisation, same network initialisation and
same random samples -> same results for examiners/debugging.

**Q9. What is data leakage? Give examples prevented here.**
When test information leaks into training. Prevented by: fitting `StandardScaler` only on each
training split inside a pipeline; cutting quiz answers/timing on the server; keeping answer keys
out of the browser; checking no duplicate rows across career train/test. One residual subtlety:
the career synthetic data is generated before splitting from O*NET rows; all profiles share
O*NET source values, which is by design for closed-set classes.

**Q10. What is TF-IDF?**
Term Frequency x Inverse Document Frequency. TF rewards a word appearing often in a chunk; IDF
`log((1+n)/(1+df))+1` penalises words common across many chunks. Result: words that are
frequent locally but rare globally get high weight. We use `sublinear_tf=True` so repeated
words give diminishing returns.

**Q11. Why TF-IDF instead of raw word counts?**
Raw counts overvalue common filler words ("the", "and") and long chunks. TF-IDF downweights
stop words/common terms and emphasises meaningful topic words. We also remove English stop
words, allow bigrams and filter too-common/too-rare terms.

**Q12. What is cosine similarity?**
`dot(a, b) / (||a|| * ||b||)`. It measures the angle between two vectors, ignoring their
length. Used for near-duplicate chunk removal (>= 0.92) and chunk-to-centroid centrality.

**Q13. What is K-Means? How did we choose K?**
K-Means partitions data into K groups by minimising within-cluster squared distances.
We try K = 4..min(10, n_chunks//2), require every cluster to have at least 2 chunks, and choose
K with the highest silhouette score (ties -> smaller K). `n_init=10` retries initialisation to
reduce bad local optima.

**Q14. What is silhouette score?**
For each point: `(b - a) / max(a, b)`, where `a` = mean distance to own-cluster points and
`b` = mean distance to nearest other cluster. Near 1 = well clustered; near 0 = boundary;
negative = likely wrong cluster. We average over points.

**Q15. Limitations of K-Means?**
Needs K up front, assumes convex/spherical clusters of similar spread, sensitive to
initialisation (mitigated by `n_init=10`), uses Euclidean distance in TF-IDF space, ignores
word order/semantics.

**Q16. What is a z-score?**
`(x - mean) / std`. It converts features to "how many standard deviations from average".
We z-score word count and mean IDF and combine 0.5/0.5 to get chunk complexity, because the two
quantities are on different scales.

**Q17. What is accuracy? When is it misleading?**
Fraction correct = `(TP+TN+...)/total` (multi-class: total correct / all). Misleading with
imbalanced classes: predicting the majority class can give high accuracy with zero minority
recall. Our student classes are balanced, so accuracy is fair here, but we still report macro
F1 and per-class scores.

**Q18. Precision, recall, F1? Macro vs weighted?**
Precision = TP/(TP+FP): of predicted positives, how many are right. Recall = TP/(TP+FN): of
actual positives, how many were found. F1 = harmonic mean `2PR/(P+R)`. Macro F1 = unweighted
mean across classes (treats each class equally); weighted F1 weights by class support. We use
macro F1 because we care about all three levels, including the smaller/harder class.

**Q19. Explain the NN confusion matrix.**
Rows are true levels, columns are predicted. E.g., true Average: 603 correct, 33 predicted
Fail, 31 predicted Top. No Fail/Top mix-ups. Average has the lowest precision (82.26%):
many Fail and Top attempts are pulled into Average.

**Q20. What is an ablation study?**
Re-run training with one feature or component removed to measure its contribution. Removing
`avg_time_sec` drops accuracy 90.30% -> 90.25%; using only `score_pct` gives 90.40%.
Conclusion: time contributes almost nothing on this synthetic dataset; extra features do not
improve accuracy here.

**Q21. What is cross-validation vs hold-out?**
Hold-out: one train/test split (fast, single estimate). k-fold CV: split data into k folds;
train on k-1, test on the held-out fold; repeat k times and average. We use 5-fold Stratified
KFold for the student model; career uses a single stratified 80/20 hold-out plus internal early
stopping.

**Q22. Regularisation and early stopping?**
L2 (`alpha`) adds a penalty on large weights to discourage memorisation. Early stopping stops
training when validation loss stops improving (career: 10% validation, patience 5; best
validation 23.61%, stopped at iteration 20). Both trade a little training fit for better
generalisation.

**Q23. Class imbalance: is it an issue?**
Not in the current synthetic datasets: student classes are almost equal, and career synthetic
data has exactly 64 profiles per occupation. Real data would be imbalanced; then use
stratification, class weights, macro F1, per-class recall, maybe oversampling.

### B. Neural networks

**Q24. What is an artificial neuron and an MLP?**
A neuron computes `output = activation(sum(w_i * x_i) + b)`. An MLP stacks layers of neurons
with nonlinear activations: input -> hidden layers -> output. Nonlinearity lets it learn
curved decision boundaries; a linear chain of layers would collapse to one linear model.

**Q25. Explain forward pass, loss, backpropagation, optimizer.**
Forward pass: input -> layer outputs -> prediction probabilities. Loss: cross-entropy measures
how wrong the predicted distribution is (`-sum y*log(p)` for one-hot labels). Backpropagation
uses the chain rule to compute gradients of loss w.r.t. weights. Optimizer (Adam) uses those
gradients to update weights, with adaptive step sizes.

**Q26. Why sigmoid in the student NN and ReLU in the career MLP?**
Student: sigmoid `1/(1+e^-z)` was the project requirement; outputs 0-1 smoothly. Career: ReLU
`max(0,z)` avoids sigmoid saturation on large activations, so gradients flow better in a
deeper, 910-output model. Both use softmax output because both are single-label multi-class
problems. Trade-off: sigmoid can vanish in deep nets; ReLU can have dead neurons.

**Q27. Why softmax? Can outputs be read as probabilities?**
Softmax `p_i = e^{z_i} / sum_j e^{z_j}` turns scores into positive numbers summing to 1, giving
a probability distribution over classes. It is the model's confidence under its training
distribution, not a guarantee of real-world probability; career scores are explicitly labelled
similarity, not success chance.

**Q28. Why 4 hidden layers 64-32-16-8?**
It satisfies the "deep neural network" requirement, funnels 7 inputs through progressively
smaller representations, and has only 3,283 parameters (small enough for 8,000 training rows).
But experiments show LR/RF match it; do not claim depth gave a big accuracy boost.

**Q29. What is the parameter count and why does it matter?**
3,283 for the student NN; 91,470 for the career MLP. More parameters = more capacity but also
more overfitting/memory/compute risk. Career needs many more because it has 910 output
classes.

**Q30. Why not PyTorch/TensorFlow?**
sklearn's `MLPClassifier` is already installed, handles small tabular networks cleanly, runs on
CPU, is deterministic with a seed, and avoids extra dependencies. Limits: fewer options like
dropout/batch norm, custom losses, GPU training, attention. Fine for this project size.

**Q31. Why was Neural Network selected if Logistic Regression scored slightly higher?**
The differences are tiny (90.30% vs 90.35% test, 89.86% vs 89.91% CV), within noise. The app
requires a neural network as the deliverable, so NN is saved/loaded, but we report all three
honestly in `/model/info`.

**Q32. Why did the career model use early stopping and not the student model?**
The career task is much larger (58,240 rows, 910 classes), so early stopping with a 10%
internal validation split prevents wasted epochs and overfitting (60 max, stopped at 20). The
student model was configured with fixed `max_iter=800` and L2; it is small and fast enough,
and the config is kept simple.

### C. Quiz generation

**Q33. Why use TF-IDF + K-Means instead of an LLM for quiz generation?**
No paid/external APIs allowed; local, free, deterministic, and offline. It is extractive:
questions use real sentences from the student's file, so answers are grounded. Downside: less
fluent or clever than a generative model and only tests keyword blanks.

**Q34. Why remove sentences starting with "It" or "This"?**
They depend on previous context; a cloze or question using them may not make sense alone.
`is_self_contained` rejects referential starts, page/slide references, short fragments and
phrases like "see section...".

**Q35. How is the blank word selected?**
From the chunk, pick words of length >= 4 that occur once and are in the IDF vocabulary.
Prefer noun-like candidates from the offline heuristic, then cluster topic terms. Among the
remaining pool pick the highest IDF word (then longest).

**Q36. How are distractors chosen? How does seed affect retakes?**
Candidates are words not in the sentence, not cluster terms, not blocked words, with no shared
4-letter prefix. Score by closeness in IDF to the answer; sample 3 from the 15 closest.
`?seed=N` changes the RNG for distractor choice and option order. The same documents produce
the same selected source sentences, but a new seed gives different wrong options/order, useful
for retakes. Default seed is 42.

**Q37. How do you guarantee a 3/4/3 difficulty mix?**
Each candidate gets a complexity score from z-scored word count and mean IDF, split into
easy/medium/hard by rank. Selection first tries exact one-per-cluster DP matching 3 hard / 4
medium / 3 easy. If impossible, fallback picks best-centrality questions per tier and fills
remaining by centrality. Uploaded pipeline can re-tier by complexity (lowest 3 easy, highest 3
hard) and retry when >= 10 questions exist.

**Q38. What happens if the document is too short or has no useful text?**
Fewer than 8 chunks, too few TF-IDF features, or no cluster with >= 2 chunks -> 
`document_too_short` (or `quiz_generation_failed` if vocabulary is insufficient). Empty,
unsupported, oversized (>10 MB), or scanned PDF with no text -> document errors
(`invalid_document`, `unsupported_file_type`, `file_too_large`). If some questions build but
fewer than 10, the API returns a shorter quiz.

**Q39. Why not just split every sentence and make blanks randomly?**
Central chunks represent main topics; random sentences may be trivia or mid-explanation.
Centrality + cluster coverage gives better topic coverage. Difficulty tiers and self-contained
checks improve fairness and clarity.

**Q40. What are the quiz pipeline's weak points?**
TF-IDF ignores synonyms/negation and context; K-Means needs K range; noun heuristic can blank
adjectives or miss technical nouns; cloze measures word recall/recognition more than deep
understanding; PDF formatting/no OCR is a practical limitation.

### D. Career recommender

**Q41. Why 910 occupations and not all 1,016?**
Only occupations present with all required data across all six O*NET files can have a complete
187-feature vector. Missing data would make features misleading; we use the complete
intersection of 910 codes consistently everywhere.

**Q42. Explain the 187 features in one line.**
35 skills + 52 abilities + 6 interests + 8 derived subjects + 9 tech-area shares + 77 software
tools = 187. Skills/abilities are importance scores /5, interests are /7, subjects are mean
signals, tech areas are software shares summing to 1, tools are binary presence.

**Q43. How were synthetic career profiles generated?**
For each of the 910 occupations, draw 64 profiles. Sample 5-9 skills, 5-9 abilities, 2-3
interests, 2-4 subjects, 1-3 tech areas without replacement, weighted toward stronger O*NET
values `(value+0.02)^2.5` (flatter for tech areas). For tools: 20% skip, else 2-7 tools, mostly
the occupation's own tools. Label = occupation code. Total 58,240 rows, seed 42.

**Q44. Why synthetic profiles? What is the risk of that choice?**
O*NET has no student data, so labels had to be created from occupation profiles. Risk: the
model learns the sampling rule and O*NET profile similarity, not real student suitability.
Metrics are only evidence on synthetic profiles, not real career success.

**Q45. Why does every occupation need to appear in train and test?**
With softmax over fixed classes, the model cannot output a class never seen in training.
Holding out an occupation would make its test accuracy always 0%. So we stratify profiles by
occupation and keep all 910 in both sets (0 duplicates across splits). This tests new profiles
for known occupations, not unseen occupations.

**Q46. Why is career accuracy only ~22.5% top-1 while student accuracy is ~90.3%?**
910 fine-grained, overlapping occupations vs 3 broad student levels; synthetic profiles from
neighbouring occupations look similar; chance is only 0.11% top-1. Top-5 reaches 47.04% and is
more useful for a recommendation list. The tasks are not comparable.

**Q47. What does the score returned to the user mean?**
Softmax probability for that occupation given the selected profile, rounded to 4 decimals. It
is a similarity/match score over the 910 supported occupations; it is not calibrated success,
employment or earnings probability. The API includes this in `score_note`.

**Q48. How does the recommendation explanation work? Is it real explainable AI?**
It is rule-based post-hoc explanation, not SHAP or attention. For the predicted occupation, we
compare the student's selected items with O*NET scaled values: skills/abilities/interests must
be >= 0.6, subjects >= 0.55. We show matching items, top missing skills to build, relevant
abilities, and related software. It is grounded in original O*NET values and transparent, but
it does not explain every weight in the network.

**Q49. Why ReLU here? Why is top-5 accuracy useful?**
ReLU trains better in a larger network; top-5 matches a UI that shows five choices. 47.04%
top-5 means the right occupation is in the top five on almost half of synthetic test profiles,
versus 22.53% exact top-1 and 0.55% random top-5.

**Q50. How would you improve the career model?**
Collect real validated profile/outcome data; compare a cosine-similarity baseline; use
embeddings or learning-to-rank losses; calibrate scores; add occupation-specific features and
validation checks; handle unknown occupations via open-set/similarity fallback; run 5-fold CV
for reporting.

### E. Engineering, validation and honesty

**Q51. What role does each service play?**
React: user interface. Spring Boot: authentication, storage, business flow, official timing,
calling FastAPI and stripping answer keys. FastAPI (`python-ai`): parsing, quiz generation,
grading helpers, student prediction, career recommendations, model info. Spring never sends
the answer key to the browser.

**Q52. How are bad inputs handled?**
Pydantic models validate fields, bounds and unknown keys (`extra="forbid"`): 422
`validation_error` with per-field details. Career unknown options -> 422 with readable
messages; document errors -> clear codes (`invalid_document`, `unsupported_file_type`,
`file_too_large`); missing models -> 503; prediction exceptions -> generic 500 without internal
details. All errors share one JSON envelope: `{error: {code, message, path, timestamp,
details?}}`.

**Q53. What security measures exist?**
Optional shared `SERVICE_API_KEY`; Spring sends `X-API-Key`; FastAPI compares using
`secrets.compare_digest` and returns 401 if wrong/missing. When unset, service is meant for
local development only. Answer key stays server-side. Timing is server-side. Credentials are
not logged; prediction error messages hide internals.

**Q54. Why do we need the `/predict` endpoint if `/attempts` exists?**
`/attempts` is the full flow: grade answers -> build 7 features -> predict. `/predict` takes
features directly, useful for tests, what-if analysis, and verifying the model contract.

**Q55. How is reproducibility handled?**
Fixed seeds (42) for splits, K-Means, models and synthetic data; pinned requirements in
`requirements.txt`; metrics written to JSON; saved joblib bundles; 41 automated Python tests
covering pipeline, errors, API key, student and career contracts.

**Q56. What is the biggest honest limitation of the whole project?**
No real student data. Student accuracy (~90.30%) is on simulated attempts; career top-1
(~22.53%) is on synthetic profiles. The project demonstrates a working end-to-end ML system,
not real-world prediction quality. Old notes quoting 98.9% / 6,000 attempts are invalid and
should not be used.

---

## 8. Common Traps (Do Not Say These)

- Do **not** say TF-IDF or K-Means is supervised; quiz generation has no labels.
- Do **not** say TF-IDF is a "model" that understands meaning; it is a feature-weighting method.
- Do **not** quote 98.9% accuracy or 6,000 attempts; current data is 10,000 and NN test accuracy
  is 90.30%.
- Do **not** say the neural network is clearly better than Logistic Regression; LR is slightly
  higher on test (90.35% vs 90.30%), and all models are within noise.
- Do **not** say `avg_time_sec` is important; ablation shows only 0.05 point change without it.
- Do **not** say the student dataset is real; it is simulated.
- Do **not** say career scores are chances of success or salary; they are softmax similarity
  scores.
- Do **not** say the career model was trained on real students; profiles are synthetic samples
  from O*NET.
- Do **not** compare 22.53% career top-1 directly with 90.30% student accuracy without saying
  910 classes vs 3 classes.
- Do **not** say the career model can recommend any occupation; only the 910 known closed-set
  classes.
- Do **not** say StandardScaler was fitted on the whole dataset; it sits inside the pipeline
  and fits on training folds only.
- Do **not** say sigmoid is always superior to ReLU; sigmoid was a student-model requirement,
  ReLU was chosen for the larger career MLP.
- Do **not** say the career explanation is SHAP or attention; it is threshold-based post-hoc
  text built from input selections and O*NET values.
- Do **not** say quiz difficulty is true learning difficulty; it is a heuristic (length + IDF)
  tiering.
- Do **not** say different `?seed` changes the source sentences; it changes distractors and
  option order through the RNG.

---

## 9. How to Run and Demo

**Install dependencies (from `python-ai/`):**

```
py -m pip install -r requirements.txt
```

**Retrain / rebuild artifacts:**

```
py step5_train_classifier.py
py step9_train_career_model.py
py step8_make_charts.py
```

**Run the AI service:**

```
py -m uvicorn service.main:app --host 127.0.0.1 --port 8000
```

Docs: http://localhost:8000/docs

**Run tests:**

```
py -m pytest
```

**Endpoints (`python-ai/service/main.py`):**

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service + model + career model loaded flags |
| GET | `/model/info` | Student model architecture, features, test metrics, CV, ablation |
| GET | `/career/options` | Career feature options (needs API key if set) |
| POST | `/career/recommend` | Profile -> top 5 occupations + explanations |
| POST | `/documents/quiz` | Upload file -> quiz + answer key (server-to-server) |
| POST | `/attempts` | Answers -> score, 7 features, predicted class + probabilities |
| POST | `/predict` | 7 features -> class + probabilities |

**Suggested 2-minute demo script:**

1. Upload `data/docs/02_linear_regression.md` with a seed -> show ~10 questions, difficulty
   mix 3/4/3, no answers in browser.
2. Take the quiz -> submit -> show score, 7 features, predicted class and probabilities, review.
3. Call `/career/recommend` with a software profile -> show top 5 occupations, scores, matching
   skills, skills to build, score note.
4. Open `/model/info` -> show architecture, 90.30% test, confusion matrix, CV, ablation.
5. Close with honesty: simulated student data, synthetic career profiles, current numbers not
   old 98.9% notes.
