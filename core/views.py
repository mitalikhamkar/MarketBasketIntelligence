from django.shortcuts import render


def dashboard(request):
    return render(
        request,
        "core/dashboard.html",
        {
            "active_section": "dashboard",
            "page_title": "Dashboard",
            "stats": {
                "total_transactions": 0,
                "frequent_itemsets": 0,
                "association_rules": 0,
                "average_confidence": None,
            },
            "chart_data": {
                "transaction_distribution": {"labels": [], "values": []},
                "frequent_items": {"labels": [], "values": []},
                "rule_confidence": {"labels": [], "values": []},
                "support_confidence": {"points": []},
            },
        },
    )


def section_page(request, section):
    sections = {
        "preprocessing": {
            "title": "Data Preprocessing",
            "description": "Prepare transaction data for reliable market basket analysis.",
            "detail": "Connect a dataset to begin cleaning, validating, and preparing transactions.",
        },
        "rules": {
            "title": "Association Rules",
            "description": "Explore relationships between products in customer baskets.",
            "detail": "Association rules will appear here after an analysis has been run.",
        },
        "reports": {
            "title": "Reports",
            "description": "Review and share the outcomes of your basket analysis.",
            "detail": "Your saved reports will be available here once analysis data is connected.",
        },
        "settings": {
            "title": "Settings",
            "description": "Manage your workspace preferences.",
            "detail": "Workspace settings are not configurable yet.",
        },
    }
    page = sections[section]
    return render(
        request,
        "core/section.html",
        {
            "active_section": section,
            "page_title": page["title"],
            "section_description": page["description"],
            "section_detail": page["detail"],
        },
    )
