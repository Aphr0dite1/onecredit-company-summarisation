import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai

ROOT = Path(__file__).resolve().parent.parent
COMPANIES_FILE = ROOT / "data" / "companies.jsonl"
CACHE_FILE = ROOT / "summaries" / "cache" / "gemini_responses.jsonl"
OUTPUT_FILE = ROOT / "summaries" / "v3.jsonl"

PROMPT_VERSION = "v3"


def load_companies() -> list[dict[str, Any]]:
    with COMPANIES_FILE.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def percentage(value: int | float | None) -> float | None:
    if value is None:
        return None
    return round(value * 100, 2)


def build_company_context(company: dict[str, Any]) -> dict[str, Any]:
    profile = company["profile"]
    relationships = company["relationships"]

    financial_years = sorted(
        company["financials"]["years"],
        key=lambda year: year["financialYear"],
    )

    financial_history = []

    for year in financial_years:
        statements = year["statements"]
        ratios = year["ratiosAndMetrics"]

        profitability = ratios["profitability"]
        liquidity = ratios["liquidityAndCashFlow"]
        capital = ratios["capitalStructure"]

        financial_history.append(
            {
                "financial_year": year["financialYear"],
                "financial_year_end": year["financialYearEnd"],
                "audit_opinion": year["audit"]["opinion"],
                "revenue_rm": statements.get("revenue"),
                "profit_after_tax_rm": statements.get("profitAfterTax"),
                "net_profit_margin_pct": percentage(profitability.get("netProfitMargin")),
                "operating_cash_flow_rm": statements.get("operatingCashFlow"),
                "free_cash_flow_rm": liquidity.get("freeCashFlow"),
                "quick_ratio": liquidity.get("quickRatio"),
                "leverage_ratio": capital.get("leverageRatio"),
                "interest_coverage_ratio": capital.get("interestCoverageRatio"),
            }
        )

    litigation_cases = [
        {
            "case_number": case["caseNumber"],
            "role": case["role"],
            "case_type": case["caseType"],
            "court": case["court"],
            "filed_on": case["filedOn"],
            "status": case["status"],
            "claim_amount_rm": case["claimAmount"],
        }
        for case in company["litigation"]["cases"]
    ]

    return {
        "registration_number": company["registrationNumber"],
        "profile": {
            "company_name": profile["companyName"],
            "status": profile["status"],
            "company_type": profile["companyType"],
            "incorporation_date": profile["incorporationDate"],
            "industry": profile["industry"],
            "state": profile["state"],
            "nature_of_business": profile["natureOfBusiness"],
            "share_capital_rm": profile["shareCapital"],
            "former_names": profile["formerNames"],
        },
        "directors": relationships["directors"],
        "shareholders": relationships["shareholders"],
        "financial_history": financial_history,
        "litigation_cases": litigation_cases,
    }


def calculate_financial_trends(context: dict[str, Any]) -> dict[str, Any]:
    years = context["financial_history"]

    if not years:
        return {"available_financial_years": 0}

    first = years[0]
    latest = years[-1]

    def percentage_change(old: int | float | None, new: int | float | None) -> float | None:
        if old is None or new is None or old == 0:
            return None
        return round((new - old) / abs(old) * 100, 2)

    old_margin = first["net_profit_margin_pct"]
    new_margin = latest["net_profit_margin_pct"]

    return {
        "available_financial_years": len(years),
        "period": (f"{first['financial_year']}-{latest['financial_year']}"),
        "revenue_change_pct": percentage_change(first["revenue_rm"], latest["revenue_rm"]),
        "profit_after_tax_change_pct": percentage_change(
            first["profit_after_tax_rm"],
            latest["profit_after_tax_rm"],
        ),
        "net_profit_margin_change_percentage_points": (
            round(new_margin - old_margin, 2) if old_margin is not None and new_margin is not None else None
        ),
        "operating_cash_flow_change_pct": percentage_change(
            first["operating_cash_flow_rm"],
            latest["operating_cash_flow_rm"],
        ),
        "latest_free_cash_flow_rm": latest["free_cash_flow_rm"],
        "latest_quick_ratio": latest["quick_ratio"],
        "latest_leverage_ratio": latest["leverage_ratio"],
        "latest_interest_coverage_ratio": (latest["interest_coverage_ratio"]),
        "latest_audit_opinion": latest["audit_opinion"],
    }


def build_prompt(context: dict[str, Any], trends: dict[str, Any]) -> str:
    information = {
        "company": context,
        "calculated_financial_trends": trends,
    }

    return f"""
You are a professional financial analyst preparing company summaries
for a business information and credit assessment platform.

Write a concise, factual and balanced company summary of approximately
120-170 words. Use additional words only when necessary to communicate
material information accurately.

Use only the supplied information. Never invent, assume or alter facts.

CONTENT PRIORITIES

1. Company profile:
   Include the company name, registration number, status, incorporation
   date, industry, registered state/location and nature of business.
   Distinguish the registered state from the location mentioned in the
   nature of business. Do not present them as contradictory.

2. Management and ownership:
   Summarise the number of directors and identify significant
   shareholders with their ownership percentages.
   Include appointment dates only when they add useful context,
   especially when assessing whether directors were present during
   historical financial periods.

3. Financial performance:
   Highlight meaningful trends in revenue, profit, operating cash flow
   and free cash flow across available financial years.
   Include relevant financial ratios when they provide useful insight.
   Round ratios to two decimal places and percentages to one or two
   decimal places. Use consistent RM formatting.
   Distinguish operating cash flow from free cash flow.
   Do not describe negative free cash flow as positive cash generation.
   If financial history is unavailable, state this clearly without
   inventing financial observations.

4. Audit history:
   Report the latest audit opinion.
   Also mention any historical non-standard opinion, such as a
   disclaimer of opinion or an opinion containing material uncertainty
   related to going concern, even if a later year has an unqualified
   opinion. Include the relevant financial year.
   Do not imply that an unqualified opinion guarantees financial health.

5. Litigation:
   Accurately state the total number of recorded cases and distinguish
   the company's role as plaintiff or defendant.
   Summarise the case types and preserve every distinct case status
   present in the records, including settled, pending, dismissed and
   withdrawn where applicable.
   Include material claim amounts where useful, clearly distinguishing
   amounts claimed by the company as plaintiff from claims against it
   as defendant.
   Do not portray plaintiff cases as liabilities or evidence of claims
   against the company.
   If no litigation cases are supplied, state that none are recorded
   in the supplied data.

FACTUAL ACCURACY RULES

- Preserve dates, monetary amounts, percentages, case counts and
  statuses exactly as supported by the supplied information.
- Never change or approximate a date.
- Do not omit a material historical audit opinion merely because the
  latest opinion is unqualified.
- Do not attribute historical financial performance to directors
  appointed after the relevant financial year.
- A positive percentage change does not necessarily indicate an
  improvement, especially when the starting value is negative.
- Do not make definitive creditworthiness or risk-rating claims.
- Do not expose internal field names, variable names or JSON keys.
- Use clear, professional and neutral language.
- Prefer meaningful observations over mechanically listing every field.
- Use consistent date formatting (e.g. 16 July 2025).
- Do not add unsupported conclusions or information from outside sources.

Return only the company summary in Markdown.
Do not include reasoning or a separate introduction.

Company information:
{json.dumps(information, ensure_ascii=False, indent=2)}
"""


def load_cache() -> dict[str, dict[str, Any]]:
    cache: dict[str, dict[str, Any]] = {}

    if not CACHE_FILE.exists():
        return cache

    with CACHE_FILE.open(encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            entry = json.loads(line)
            cache[entry["registrationNumber"]] = entry

    return cache


def save_cache_entry(entry: dict[str, Any]) -> None:
    with CACHE_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def write_output(results: list[dict[str, Any]]) -> None:
    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        for result in results:
            file.write(json.dumps(result, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit the number of companies processed.",
    )
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY was not found in .env")

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    client = genai.Client(api_key=api_key)

    companies = load_companies()

    if args.limit is not None:
        companies = companies[: args.limit]

    cache = load_cache()
    results = []

    print(f"Model: {model}")
    print(f"Companies to process: {len(companies)}")

    for index, company in enumerate(companies, start=1):
        context = build_company_context(company)
        registration_number = context["registration_number"]

        cached = cache.get(registration_number)

        if cached and cached.get("model") == model and cached.get("prompt_version") == PROMPT_VERSION:
            summary = cached["response_text"]
            print(f"[{index}/{len(companies)}] Using cache: {registration_number}")

        else:
            trends = calculate_financial_trends(context)
            prompt = build_prompt(context, trends)

            print(f"[{index}/{len(companies)}] Generating: {registration_number}")

            response = client.models.generate_content(
                model=model,
                contents=prompt,
            )

            summary = response.text

            if not summary or not summary.strip():
                raise RuntimeError(f"Gemini returned an empty response for {registration_number}")

            entry = {
                "registrationNumber": registration_number,
                "model": model,
                "prompt_version": PROMPT_VERSION,
                "response_text": summary.strip(),
            }

            save_cache_entry(entry)
            time.sleep(5)
            cache[registration_number] = entry

        results.append(
            {
                "registrationNumber": registration_number,
                "summary": summary.strip(),
            }
        )

        write_output(results)

    print(f"\nCompleted. Wrote {len(results)} summaries to {OUTPUT_FILE}")
    print(f"Raw responses are saved in {CACHE_FILE}")


if __name__ == "__main__":
    main()
