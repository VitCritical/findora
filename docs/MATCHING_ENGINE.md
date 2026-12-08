# Hybrid Matching Engine Design

## 1. Design Philosophy

We **do not** ask an LLM to look at two photos and guess a percentage. Instead, we use a **4-stage hybrid pipeline** that is fast, deterministic in scoring, and fully explainable:

1. **Multimodal Attribute Extraction** (Gemini Vision + Text)
2. **Semantic Vector Retrieval** (`pgvector` cosine similarity)
3. **Deterministic Weighted Scoring** (Python math over structured evidence)
4. **LLM Contextual Investigation** (Explains conflicts & edge cases)

## 2. Why Not CLIP?

- Running CLIP locally requires PyTorch + model weights (~600 MB–1.5 GB), which exceeds lightweight PaaS RAM limits (e.g., Render 512 MB) and risks violating hackathon repo/binary constraints.
- CLIP produces opaque 512-d vectors without structured attributes—it cannot tell you *why* two items matched or extract text like a brand name or university ID prefix.
- **Gemini Vision → Structured JSON → Canonical Text Embedding** gives both visual-semantic recall and human-readable evidence for verification questions.

## 3. Canonical Attribute Schema (`ExtractedAttributes`)

```python
class ExtractedAttributes(BaseModel):
    category: Literal["electronics", "wallet_id", "keys", "bags", "accessories", "books", "clothing", "other"]
    item_type: str               # e.g., "over-ear headphones", "bifold wallet"
    primary_color: str           # normalized lowercase color
    secondary_color: str | None
    material: str | None         # e.g., "leather", "matte plastic", "aluminum"
    brand_model: str | None      # e.g., "Sony WH-1000XM4"
    shape_size: str | None       # e.g., "compact rectangular"
    distinctive_features: list[str]  # e.g., ["red lightning sticker", "scratched corner"]
    visible_text: list[str]      # OCR'd text if any
    image_quality: Literal["clear", "blurry", "dark", "partial", "no_image"]
```

## 4. Weighted Explainable Scoring Formula

Given a `lost_report` $L$ and a candidate `found_report` $F$, we compute sub-scores in $[0.0, 1.0]$:

$$S_{\text{total}} = 0.35 \cdot S_{\text{attr}} + 0.30 \cdot S_{\text{sem}} + 0.20 \cdot S_{\text{loc}} + 0.15 \cdot S_{\text{time}}$$

| Component | Weight | How It Is Computed |
| :--- | :--- | :--- |
| **Attribute Match ($S_{\text{attr}}$)** | `0.35` | Deterministic overlap on `category` (hard gate or heavy penalty if mismatched), `primary_color`, `material`, `brand_model`, and fuzzy token overlap on `distinctive_features`. |
| **Semantic Similarity ($S_{\text{sem}}$)** | `0.30` | `1 - cosine_distance(L.embedding, F.embedding)` from `pgvector`. |
| **Location Proximity ($S_{\text{loc}}$)** | `0.20` | `1.0` if exact `location_zone` match; `0.5` if adjacent/same campus sector; `0.15` if different zones (items get moved!). |
| **Time Plausibility ($S_{\text{time}}$)** | `0.15` | Found time should ideally be $\ge$ Lost time (with $\pm 2\text{h}$ tolerance for user reporting error). Exponential decay over days between `lost.occurred_at` and `found.occurred_at`. |

### Thresholds & Edge Cases
- **Minimum Candidate Threshold**: `S_total >= 0.45` to be saved in `potential_matches`.
- **Blurry/Missing Image**: If `image_quality` is `"blurry"` or `"no_image"`, we do not penalize missing `brand_model` or `material` in $S_{\text{attr}}$ (we normalize over available fields) and note `"incomplete visual evidence"` in `score_breakdown`.
- **Time/Location Conflicts**: If $F$ was found 4 hours *before* $L$ was reported lost (possible user typo), or in a different building, we record a `conflict_flag` in `score_breakdown` rather than silently dropping a strong visual/semantic match.
- **No Fake Probabilities**: The UI displays `Match Score: 0.82 (Strong Evidence)` + the exact breakdown (e.g., `Attributes: 0.90 | Semantic: 0.84 | Location: 1.00 | Time: 0.65`), never `"82% probability of ownership"`.

