# routing_service.py
#
# This file decides which type of question the user is asking,
# so we know which document collections to search.
#
# We call this "routing" — routing the question to the right place.
#
# There are 6 routes (question types):
#   1. finance_route       — questions about money, budgets, revenue
#   2. engineering_route   — questions about code, systems, deployments
#   3. marketing_route     — questions about campaigns, customers, brand
#   4. hr_general_route    — questions about policies, leave, onboarding
#   5. hr_data_route       — questions about specific employee records
#   6. cross_department_route — questions spanning multiple departments
#
# How routing works:
#   Step 1: Try the semantic router (AI-powered, more accurate)
#   Step 2: If that fails, fall back to simple keyword matching

import logging

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# ROUTE NAME CONSTANTS
# Using constants avoids typos when comparing route names elsewhere.
# ─────────────────────────────────────────────

ROUTE_FINANCE          = "finance_route"
ROUTE_ENGINEERING      = "engineering_route"
ROUTE_MARKETING        = "marketing_route"
ROUTE_HR_GENERAL       = "hr_general_route"
ROUTE_HR_DATA          = "hr_data_route"
ROUTE_CROSS_DEPARTMENT = "cross_department_route"
ROUTE_DEFAULT          = "hr_general_route"   # used when no route matches


# ─────────────────────────────────────────────
# ROUTE → COLLECTIONS MAP
# This tells us which document collections to search for each route.
# ─────────────────────────────────────────────

ROUTE_TO_COLLECTIONS = {
    ROUTE_FINANCE:          ["finance", "general"],
    ROUTE_ENGINEERING:      ["engineering", "general"],
    ROUTE_MARKETING:        ["marketing", "general"],
    ROUTE_HR_GENERAL:       ["general"],
    ROUTE_HR_DATA:          ["hr", "general"],
    ROUTE_CROSS_DEPARTMENT: ["general", "finance", "engineering", "marketing", "hr"],
}

# The "primary" (department-specific) collection required by each route.
# Routes that only need "general" (or span all departments) have no primary — set to None.
# Used in chat.py to deny queries when the user's role doesn't include the required department.
ROUTE_PRIMARY_COLLECTION = {
    ROUTE_FINANCE:          "finance",
    ROUTE_ENGINEERING:      "engineering",
    ROUTE_MARKETING:        "marketing",
    ROUTE_HR_DATA:          "hr",
    ROUTE_HR_GENERAL:       None,   # only needs general — everyone can access
    ROUTE_CROSS_DEPARTMENT: None,   # spans all departments — use intersection
}


# ─────────────────────────────────────────────
# EXAMPLE QUESTIONS PER ROUTE
# These example sentences are used to train the semantic router.
# The more examples, the more accurately it can classify new questions.
# ─────────────────────────────────────────────

FINANCE_EXAMPLES = [
    "What is the Q3 revenue forecast?",
    "Show me the balance sheet for last year",
    "What are the outstanding accounts payable?",
    "Give me the budget variance report for marketing",
    "What is our current cash flow position?",
    "Explain the tax compliance requirements for FY2025",
    "What are the capital expenditure limits for this quarter?",
    "How do we handle foreign currency exchange reconciliation?",
    "What is the policy for expense reimbursements over 500?",
    "Show the profit and loss statement for Q2",
    "What are the depreciation schedules for fixed assets?",
    "How is the annual audit process structured?",
    "What is our debt-to-equity ratio?",
    "Explain the revenue recognition policy",
    "What are the financial controls for vendor payments?",
    "How do we report financial irregularities?",
    "What is the process for budget approvals?",
    "Summarize the investor relations quarterly update",
]

ENGINEERING_EXAMPLES = [
    "What is the API rate limit for the payment gateway?",
    "How do we handle database migrations in production?",
    "What is the CI/CD pipeline configuration?",
    "Explain the microservices architecture for the lending platform",
    "What are the coding standards for Python backend services?",
    "How do we deploy to the Kubernetes cluster?",
    "What is the incident response procedure for system outages?",
    "What libraries are approved for use in production?",
    "How do we handle secrets and environment variables?",
    "What is the disaster recovery plan for the database?",
    "Explain the event-driven architecture using Kafka",
    "What are the security requirements for new APIs?",
    "How is load balancing configured for the trading engine?",
    "What is the SLA for the core banking system?",
    "How do we conduct code reviews?",
    "What are the performance benchmarks for the recommendation engine?",
    "Explain the data pipeline for fraud detection",
    "How do we handle third-party API failures?",
]

MARKETING_EXAMPLES = [
    "What is the Q4 marketing campaign budget?",
    "How did the recent product launch perform?",
    "What are the target customer segments for our new loan product?",
    "What is the brand guidelines document?",
    "How do we measure campaign ROI?",
    "What social media channels are approved for promotions?",
    "What is the process for approving marketing collateral?",
    "What are the results of the latest customer satisfaction survey?",
    "How do we handle customer complaints on social media?",
    "What is the content calendar for this quarter?",
    "Explain the digital marketing strategy for retail banking",
    "What are the compliance rules for financial product advertising?",
    "What are the lead generation metrics for the mortgage product?",
    "How do we segment email marketing lists?",
    "What is the referral program structure?",
    "Who are our main competitors and what are their strategies?",
    "What is the NPS score for the last quarter?",
    "How do we track customer acquisition cost?",
]

HR_GENERAL_EXAMPLES = [
    "What is the leave policy for employees?",
    "How many annual leave days do employees get?",
    "What is the process for applying for sick leave?",
    "What are the work-from-home guidelines?",
    "What is the performance review schedule?",
    "How do I submit an expense claim?",
    "What is the company travel policy?",
    "What benefits are available to full-time employees?",
    "What is the onboarding process for new hires?",
    "How do I report a workplace grievance?",
    "What is the code of conduct for employees?",
    "What is the overtime policy?",
    "How do I update my personal information in HR?",
    "What is the dress code policy?",
    "What training programs are available?",
    "How do I apply for parental leave?",
    "What is the policy on secondary employment?",
    "What are the public holidays for this year?",
    "How do I request a salary certificate?",
    "What is the notice period for resignation?",
]

HR_DATA_EXAMPLES = [
    "Show me the employee details for FINEMP1011",
    "What is the salary of John Doe?",
    "How many leave days does employee FINEMP1050 have left?",
    "List all employees in the Finance department",
    "What is the performance rating of the engineering team?",
    "Show attendance percentage for employees in Mumbai",
    "Who are the active employees under manager FINEMP1441?",
    "What is the headcount by department?",
    "Show me employees who joined in 2024",
    "Which employees have a performance rating of 5?",
    "What is the average salary in the Sales department?",
    "List all employees who have exited the company",
    "Show me employees with low attendance below 80 percent",
    "What is the leave balance for marketing employees?",
    "Who are the Directors in the company?",
    "Show employee details by employee ID",
    "What is the workforce distribution across locations?",
    "How many full-time vs part-time employees do we have?",
]

CROSS_DEPARTMENT_EXAMPLES = [
    "What is the cross-functional project governance framework?",
    "How do finance and engineering collaborate on platform costs?",
    "What is the process for a marketing and tech joint initiative?",
    "How do we handle cross-department budget transfers?",
    "What is the escalation process for inter-department disputes?",
    "How does the product roadmap align with financial planning?",
    "What is the data sharing policy between departments?",
    "How do engineering and compliance teams work together on audits?",
    "What are the communication protocols between remote teams?",
    "How do we coordinate a company-wide regulatory compliance review?",
    "What is the joint KPI framework for business and tech teams?",
    "How do we manage vendor contracts that involve multiple departments?",
    "What is the approval chain for cross-functional headcount additions?",
    "How does marketing report campaign costs to finance?",
    "What are the SLAs between internal teams?",
    "How does the company handle org-wide policy changes?",
    "What is the procedure for a company-wide risk assessment?",
    "How do we align quarterly OKRs across departments?",
]


# ─────────────────────────────────────────────
# SEMANTIC ROUTER (AI-powered)
# We build the router once and reuse it.
# ─────────────────────────────────────────────

# This holds our router after it's been built the first time
_semantic_router = None


def build_semantic_router():
    """
    Build the semantic router using example sentences for each route.
    The router uses an AI embedding model to understand question meaning,
    not just keywords.

    We only build it once and store it in _semantic_router.
    """
    global _semantic_router

    # If already built, return the existing one
    if _semantic_router is not None:
        return _semantic_router

    try:
        from semantic_router import Route
        from semantic_router.routers import SemanticRouter
        from semantic_router.encoders import HuggingFaceEncoder

        # Use the same embedding model as our document ingestion
        encoder = HuggingFaceEncoder(name="sentence-transformers/all-MiniLM-L6-v2")

        # Create a Route for each question type with example sentences
        routes = [
            Route(name=ROUTE_FINANCE,          utterances=FINANCE_EXAMPLES),
            Route(name=ROUTE_ENGINEERING,      utterances=ENGINEERING_EXAMPLES),
            Route(name=ROUTE_MARKETING,        utterances=MARKETING_EXAMPLES),
            Route(name=ROUTE_HR_GENERAL,       utterances=HR_GENERAL_EXAMPLES),
            Route(name=ROUTE_HR_DATA,          utterances=HR_DATA_EXAMPLES),
            Route(name=ROUTE_CROSS_DEPARTMENT, utterances=CROSS_DEPARTMENT_EXAMPLES),
        ]

        _semantic_router = SemanticRouter(encoder=encoder, routes=routes)
        logger.info("Semantic router built with %d routes", len(routes))

    except Exception as error:
        logger.warning("Could not build semantic router: %s. Will use keyword fallback.", error)
        _semantic_router = None

    return _semantic_router


# ─────────────────────────────────────────────
# KEYWORD FALLBACK ROUTER
# If the semantic router is unavailable, we use simple keyword matching.
# Less accurate, but always works.
# ─────────────────────────────────────────────

# Each item: (list of keywords, route name)
# We check if any keyword appears in the question
KEYWORD_ROUTE_MAP = [
    (
        ["revenue", "budget", "cash flow", "invoice", "tax", "audit",
         "balance sheet", "profit", "loss", "expenditure", "capex", "payroll",
         "finance", "financial", "accounting", "cost", "expense reimbursement"],
        ROUTE_FINANCE,
    ),
    (
        ["api", "deploy", "kubernetes", "database", "ci/cd", "code", "pipeline",
         "microservice", "kafka", "sla", "incident", "latency", "server",
         "backend", "frontend", "architecture", "devops", "engineering"],
        ROUTE_ENGINEERING,
    ),
    (
        ["campaign", "brand", "marketing", "nps", "customer acquisition",
         "social media", "content calendar", "lead generation", "advertisement",
         "roi", "product launch", "segment", "collateral"],
        ROUTE_MARKETING,
    ),
    (
        ["employee id", "finemp", "employee details", "salary of", "headcount",
         "attendance percentage", "leave balance", "performance rating", "workforce",
         "employees in department", "active employees", "employee list",
         "designation level", "employment type", "date of joining", "exit date"],
        ROUTE_HR_DATA,
    ),
    (
        ["leave policy", "sick leave", "annual leave", "work from home", "wfh",
         "performance review", "expense claim", "travel policy", "benefits",
         "onboarding", "grievance", "code of conduct", "overtime", "parental leave",
         "notice period", "resignation", "holiday", "hr policy", "salary certificate"],
        ROUTE_HR_GENERAL,
    ),
    (
        ["cross-functional", "cross department", "cross-department", "inter-department",
         "joint initiative", "escalation", "collaboration between",
         "multiple departments", "org-wide", "company-wide"],
        ROUTE_CROSS_DEPARTMENT,
    ),
]


def keyword_route(query):
    """
    Match the query against keyword lists to find the best route.
    Counts how many keywords from each route appear in the query,
    and returns the route with the most matches.
    """
    query_lower = query.lower()
    best_route = ROUTE_DEFAULT
    best_match_count = 0

    for keywords, route_name in KEYWORD_ROUTE_MAP:
        # Count how many keywords from this route appear in the query
        match_count = 0
        for keyword in keywords:
            if keyword in query_lower:
                match_count += 1

        # If this route matches more keywords, it becomes the best candidate
        if match_count > best_match_count:
            best_match_count = match_count
            best_route = route_name

    return best_route


# ─────────────────────────────────────────────
# MAIN ROUTING FUNCTION
# ─────────────────────────────────────────────

def route_query(query):
    """
    Decide which route (question type) the query belongs to.

    Step 1: Try the semantic router (AI-powered)
    Step 2: If that fails, use keyword matching as fallback

    Returns a route name string like "finance_route".
    """
    # Step 1: Try the semantic router
    router = build_semantic_router()

    if router is not None:
        try:
            result = router(query)
            if result.name:
                logger.debug("Semantic router chose: %s", result.name)
                return result.name
        except Exception as error:
            logger.warning("Semantic router error: %s. Using keyword fallback.", error)

    # Step 2: Fall back to keyword matching
    route = keyword_route(query)
    logger.debug("Keyword router chose: %s", route)
    return route


def get_collections_for_route(route):
    """
    Return the list of collections to search for a given route name.
    If the route is unknown, default to ["general"].
    """
    return ROUTE_TO_COLLECTIONS.get(route, ["general"])


def get_primary_collection_for_route(route):
    """
    Return the single department collection that the route specifically targets,
    or None if the route only requires general access (hr_general_route)
    or spans all departments (cross_department_route).

    This is used in chat.py to detect when a user is asking about a department
    they don't have access to — so we can deny the query immediately instead
    of silently falling back to general or their own department.
    """
    return ROUTE_PRIMARY_COLLECTION.get(route, None)
