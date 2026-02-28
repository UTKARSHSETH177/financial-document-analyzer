## Importing libraries and files
from crewai import Task

from agents import financial_analyst, verifier, investment_advisor, risk_assessor
from tools import search_tool, read_financial_document

## Creating a task to analyze financial documents
analyze_financial_document_task = Task(
    description=(
        "Thoroughly analyze the financial document to answer the user's query: {query}\n"
        "Read the financial document located at {file_path} using the Read Financial Document tool.\n"
        "Extract key financial metrics including revenue, net income, profit margins, EPS, and cash flow.\n"
        "Identify significant trends, year-over-year changes, and notable financial events.\n"
        "Search the internet for current market context and recent news about the company.\n"
        "Provide a comprehensive, data-driven analysis with specific numbers from the document."
    ),
    expected_output=(
        "A detailed financial analysis report including:\n"
        "1. Executive Summary - Key findings and highlights\n"
        "2. Financial Metrics - Revenue, net income, margins, EPS, and other key figures\n"
        "3. Trend Analysis - Year-over-year comparisons and notable trends\n"
        "4. Market Context - Current market conditions and industry positioning\n"
        "5. Key Risks and Opportunities identified from the financial data\n"
        "All figures should be sourced directly from the document with proper citations."
    ),
    agent=financial_analyst,
    tools=[read_financial_document, search_tool],
    async_execution=False,
)

## Creating an investment analysis task
investment_analysis_task = Task(
    description=(
        "Based on the financial document at {file_path}, provide investment analysis for: {query}\n"
        "Review the key financial ratios: P/E ratio, debt-to-equity, ROE, current ratio, etc.\n"
        "Evaluate the company's growth trajectory, competitive position, and market valuation.\n"
        "Consider both fundamental analysis and current market sentiment.\n"
        "Provide balanced investment recommendations suitable for different risk profiles."
    ),
    expected_output=(
        "A structured investment analysis including:\n"
        "1. Valuation Assessment - Is the stock fairly valued, overvalued, or undervalued?\n"
        "2. Financial Health Score - Based on key ratios and metrics\n"
        "3. Growth Outlook - Short-term and long-term growth prospects\n"
        "4. Investment Recommendations - For conservative, moderate, and aggressive investors\n"
        "5. Price Targets - If applicable, with supporting rationale\n"
        "6. Important Disclaimers - This is analysis, not personalized financial advice."
    ),
    agent=investment_advisor,
    tools=[read_financial_document, search_tool],
    async_execution=False,
)

## Creating a risk assessment task
risk_assessment_task = Task(
    description=(
        "Conduct a comprehensive risk assessment based on the financial document at {file_path}.\n"
        "User query context: {query}\n"
        "Identify and evaluate key risk factors: market risk, credit risk, liquidity risk, and operational risk.\n"
        "Analyze the company's debt structure, cash reserves, and financial stability.\n"
        "Assess industry-specific risks and macroeconomic factors that could impact performance.\n"
        "Provide a clear risk rating and actionable mitigation strategies."
    ),
    expected_output=(
        "A comprehensive risk assessment report including:\n"
        "1. Overall Risk Rating - Low/Medium/High with justification\n"
        "2. Key Risk Factors - Identified and ranked by severity\n"
        "3. Financial Stability Analysis - Debt levels, liquidity, cash position\n"
        "4. Market & Industry Risks - External factors that could impact the company\n"
        "5. Risk Mitigation Strategies - Practical recommendations for investors\n"
        "6. Stress Test Scenarios - Best case, base case, and worst case projections."
    ),
    agent=risk_assessor,
    tools=[read_financial_document, search_tool],
    async_execution=False,
)

## Creating a verification task
verification_task = Task(
    description=(
        "Verify that the uploaded document at {file_path} is a legitimate financial document.\n"
        "Check for the presence of standard financial components: income statement, balance sheet, cash flow statement.\n"
        "Verify that financial figures are consistent and properly formatted.\n"
        "Identify the company name, reporting period, and document type."
    ),
    expected_output=(
        "A verification report including:\n"
        "1. Document Type - Identified type (annual report, quarterly filing, earnings release, etc.)\n"
        "2. Company Information - Company name and reporting period\n"
        "3. Completeness Check - Which standard financial statements are present\n"
        "4. Data Integrity - Any inconsistencies or formatting issues found\n"
        "5. Verification Status - VERIFIED or FLAGGED with explanation."
    ),
    agent=verifier,
    tools=[read_financial_document],
    async_execution=False,
)
