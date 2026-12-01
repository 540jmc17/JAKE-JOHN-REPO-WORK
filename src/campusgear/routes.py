from flask import Blueprint, abort, render_template

from .business_logic.equipment_management import (
    get_catalog,
    get_equipment,
    get_equipment_history,
)

from .business_logic.user_access import current_user

# Requirement 27 drafted with OpenAI Codex for
# Jake Crawford and John Pannell. Pending their review.

site = Blueprint("site", __name__)


@site.get("/")
def home():
    return render_template(
        "home.html",
        active_page="home",
    )


@site.get("/catalog")
def catalog():
    items = get_catalog()

    available_count = sum(
        1 for item in items
        if item["status"] == "available"
    )

    return render_template(
        "catalog.html",
        active_page="catalog",
        items=items,
        available_count=available_count,
    )


# Requirement 27: Equipment details and authorized history.
@site.get("/equipment/<int:equipment_id>")
def equipment_details(equipment_id):
    item = get_equipment(equipment_id)

    if item is None:
        abort(404)

    return render_template(
        "equipment_details.html",
        active_page="catalog",
        item=item,
        history=get_equipment_history(
            equipment_id, current_user()
        ),
        error=None,
    )


@site.get("/about")
def about():
    return render_template(
        "about.html",
        active_page="about",
    )
