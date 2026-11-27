# OneCreditMY Company Summarisation – Case Study

## 1. What a good summary is for this team, and why

The objective of this project is to develop an automated solution that generates concise, factual and balanced company summaries from structured company information.

The solution processes 50 synthetic Malaysian company records containing company profiles, management and ownership information, financial statements, financial ratios, audit opinions and litigation records.

The generated summaries are intended to support a business information and credit assessment platform by presenting relevant company information in a format that is easier to understand and review.



A good company summary should provide a clear overview of a company's background, financial performance and relevant business information without overwhelming the reader.

I prioritised the following qualities:

- **Factual accuracy:** Every statement should be supported by the supplied data. The model should not invent information or make unsupported assumptions.
- **Relevance:** Important information, such as financial trends, audit opinions and litigation records, should receive appropriate attention.
- **Balance:** Both positive and negative observations should be presented objectively.
- **Conciseness:** The summary should communicate meaningful information without mechanically listing every available data field.
- **Consistency:** Financial figures, dates, percentages and terminology should be presented consistently across companies.
- **Transparency:** Missing financial information or unavailable records should be acknowledged rather than replaced with assumptions.

Particular care is required when interpreting litigation records. A company appearing as a plaintiff should not be treated as having a liability merely because it is involved in litigation. Similarly, historical audit opinions should not be overlooked simply because the latest audit opinion is unqualified.

## 2. What you built
### Solution Architecture
The solution was implemented in Python using Google's Gemini API.

The processing pipeline consists of the following stages:

1. **Data ingestion:** Read company records from `data/companies.jsonl`.
2. **Data preparation:** Extract relevant information from company profiles, relationships, financial statements, ratios, audit records and litigation cases.
3. **Financial trend calculation:** Calculate changes in revenue, profit after tax, net profit margin and operating cash flow across available financial years.
4. **Prompt construction:** Combine the prepared company information and calculated financial trends into a structured prompt.
5. **LLM summarisation:** Send the prompt to Gemini to generate a factual and concise company summary.
6. **Response caching:** Save raw model responses together with the model name and prompt version to avoid unnecessary API calls during repeated evaluations.
7. **Output generation:** Write the summaries into a JSONL file, with one company summary per line.

The generated output is stored in `summaries/v3.jsonl`, while raw model responses are stored in `summaries/cache/gemini_responses.jsonl`.

The implementation also supports a `--limit` argument for processing a smaller number of companies during testing. Results are written incrementally so that completed summaries remain available if generation is interrupted.

A five-second delay is applied between API requests to reduce the likelihood of exceeding the Gemini API's free-tier request limits.

### Data Preparation and Financial Analysis

Rather than sending the entire raw company record directly to the model, I prepared a structured context containing information relevant to the summary.

The extracted information includes:

- Company registration number, name, status, incorporation date, industry and nature of business.
- Directors and shareholders, including ownership percentages.
- Financial history, including revenue, profit after tax, operating cash flow and free cash flow.
- Financial ratios, including net profit margin, quick ratio, leverage ratio and interest coverage ratio.
- Audit opinions across available financial years.
- Litigation case types, company roles, filing dates, statuses and claim amounts.

I also calculated financial trends programmatically before passing the information to the LLM. This helps separate numerical calculations from natural-language generation.

For example, percentage changes in revenue and profit after tax are calculated using the earliest and latest available financial years. Net profit margin changes are expressed in percentage points.

Special handling was included for missing financial values and zero starting values to avoid invalid calculations. Negative starting values are also treated cautiously because a positive percentage change does not necessarily represent an improvement in financial performance.

### Prompt Engineering and Iteration

I used an iterative approach to improve the quality and consistency of the generated summaries.

The initial prompt focused on generating general company summaries. Subsequent iterations introduced clearer content priorities, word-length guidance and additional factual accuracy requirements.

The final prompt, V3, instructs the model to:

- Produce summaries of approximately 120–170 words.
- Cover company background, management, ownership and financial performance.
- Distinguish operating cash flow from free cash flow.
- Include the latest audit opinion and relevant historical non-standard audit opinions.
- Distinguish plaintiff and defendant roles in litigation.
- Preserve relevant litigation statuses and claim amounts.
- Avoid unsupported creditworthiness conclusions.
- Acknowledge missing financial history without inventing observations.

The V3 prompt also includes explicit instructions for handling potentially misleading financial changes, historical audit opinions and litigation roles.

## 3. How you know whether it's good
### Evaluation and Results
#### Output validation

The final V3 output was checked against the original dataset.

| Validation check | Result |
|---|---:|
| Source companies | 50 |
| Generated summaries | 50 |
| Unique registration numbers | 50 |
| Empty summaries | 0 |
| Missing companies | 0 |
| Unexpected companies | 0 |
| Duplicate registration numbers | 0 |

All structural validation checks passed.

#### Summary length comparison

I compared the V2 and V3 outputs to assess the effect of prompt refinement on summary length.

| Metric | V2 | V3 |
|---|---:|---:|
| Total summaries | 50 | 50 |
| Average word count | 181.1 | 157.0 |
| Shortest summary | 116 | 98 |
| Longest summary | 251 | 194 |
| Summaries within 120–170 words | 16 (32%) | 40 (80%) |

V3 reduced the average summary length by approximately 13.3% compared with V2. The proportion of summaries within the intended 120–170-word range increased from 32% to 80%.

This indicates that the more explicit content priorities and length guidance improved consistency while retaining flexibility for companies with more complex records.

#### Targeted factual accuracy checks

In addition to structural validation, I manually reviewed selected company summaries against their original records.

The checks focused on areas where an LLM could easily misinterpret structured information:

- **Historical audit opinions:** Verified that non-standard opinions were retained even when a later financial year had an unqualified opinion.
- **Litigation roles:** Checked that plaintiff cases were not incorrectly described as liabilities or claims against the company.
- **Litigation statuses:** Compared reported case counts and status breakdowns with the source records.
- **Financial figures:** Checked selected revenue, profit and cash flow figures against the underlying financial data.
- **Dates:** Checked that dates were not incorrectly reformatted or altered.

All three companies identified in the dataset with non-standard historical audit opinions were checked. The reviewed V3 summaries represented these opinions correctly.

These checks provided useful evidence of factual consistency, although they were targeted spot checks rather than a complete manual review of every statement in all 50 summaries.

## 4. What you'd do next, and how you'd keep improving it

Although the solution successfully generates summaries for all 50 companies, several improvements could strengthen it further.

**Automated factual validation:** Additional validation could compare numerical values, dates, case counts and audit opinions in generated summaries against the original records.

**Structured output validation:** A more structured generation format could make it easier to validate individual summary components before producing the final Markdown text.

**Broader quality evaluation:** Human evaluation could be conducted using a scoring framework covering factual accuracy, completeness, relevance, readability and consistency.

**Improved financial interpretation:** Additional financial metrics and year-by-year comparisons could provide deeper insights, provided that the underlying data is sufficiently complete.

**Error handling and reliability:** Retry mechanisms, API failure handling and more detailed logging could improve reliability when processing larger datasets.

### Conclusion

This project demonstrates an end-to-end approach to automating company summarisation using structured data processing, financial trend calculations and large language models.

A key design consideration was separating deterministic calculations from language generation. Financial changes and other numerical observations are prepared programmatically, while the LLM focuses on communicating the information in a concise and readable format.

Through iterative prompt refinement, response caching, structural validation and targeted factual checks, the final implementation generated summaries for all 50 companies while improving consistency in summary length.

The solution provides a foundation that could be extended with more comprehensive automated validation and human evaluation before being used in a production credit assessment workflow.