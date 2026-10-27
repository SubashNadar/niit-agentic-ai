def assess_complexity(description: str) -> str:
    """
    TASK 1: Implement heuristic-based routing for support tickets.

    Heuristic Rules:
    1. Check for Complex Keywords:
       If the description contains words like '500', 'error', 'bug', 'crash',
       'analyze', 'failed', 'deployment', 'critical', 'api', etc.
       -> Return "complex"

    2. Check for Simple Keywords:
       If the description contains words like 'billing', 'invoice',
       'address', 'update', 'status', 'account', 'reset', etc.
       -> Return "simple"

    3. Length Metric:
       If the word count of the description is > 50 words.
       -> Return "complex"

    Default: Return "simple"
    """

    # Lowercase the description for case-insensitive matching
    description_lower = description.lower()

    # Define keyword lists for Complex triggers
    complex_keywords = {'500', 'error', 'bug', 'crash', 'analyze', 'failed', 'deployment', 'critical', 'api', 'exception', 'issue', 'problem', 'broken', 'not working'}

    # Define keyword lists for Simple triggers
    simple_keywords = {'billing', 'invoice', 'address', 'update', 'status', 'account', 'reset', 'password', 'faq'}

    # Rule 1: Check for Complex Keywords
    for keyword in complex_keywords:
        if keyword in description_lower:
            return "complex"

    # Rule 2: Check for Simple Keywords
    for keyword in simple_keywords:
        if keyword in description_lower:
            return "simple"

    # Rule 3: Length-based heuristic (> 50 words = complex)
    word_count = len(description.split())
    if word_count > 50:
        return "complex"

    # Default: Return simple
    return "simple"
