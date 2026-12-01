# Jake and John: only the required edits

Requirements 17, 20, and 27. Prepared from your original
`PROJECT-3-GROUP18-sprint2.zip` on December 1, 2026.

**Keep all original comments, documentation, existing functions, and formatting.**
Use the small edits below for the six existing files. Create the three new files
at the end. The original staff home, database schema, dependencies, and all team
documents remain unchanged.

The corrected ZIP already includes these edits in complete files with the
original comments retained. If you use those files, the manual edits below are
already done. If earlier shortened versions were pasted into GitHub, use the
corrected ZIP's corresponding files to restore the original comments.

Apply these edits on a branch containing the Sprint 2 application. The
`main`/`sprint3` branches inspected earlier contained planning documents only.

## 1. src/campusgear/business_logic/equipment_management.py

Find this exact code:

```python
from ..db import insert_record, list_equipment, transaction
```

Replace only that code with:

```python
from ..db import get_record, insert_record, list_equipment, transaction
```

Immediately after the existing `EquipmentError` class, add this separate class. Leave `EquipmentError` and its original docstring unchanged.

```python
class EquipmentNotFound(EquipmentError):
    """The requested equipment does not exist (mapped to HTTP 404)."""
```

Add the following block at the bottom of the file, after `get_catalog()`.

```python
# Sprint 3 additions drafted with OpenAI Codex for Jake Crawford and John
# Pannell, December 1, 2026; pending their review.
# Requirements 17, 20, and 27. Staff routes authorize all writes and check CSRF;
# history receives the authenticated viewer, never a role supplied in a form.
def get_equipment(equipment_id):
    """Read one item's public details, returning None for an unknown ID."""
    with transaction(_db_path()) as connection:
        return get_record(connection, "equipment", equipment_id)


def update_equipment(equipment_id, form):
    """Save the four editable fields without changing asset ID or availability.

    Required text is trimmed, and name/category/condition follow the existing
    200-character limit. Invalid input leaves the entire item unchanged.
    """
    fields = ("name", "category", "description", "condition")
    data = {field: (form.get(field) or "").strip() for field in fields}
    with transaction(_db_path()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if get_record(connection, "equipment", equipment_id) is None:
            raise EquipmentNotFound("That equipment item does not exist.")
        missing = [field for field, value in data.items() if not value]
        if missing:
            raise EquipmentError("Please fill in: " + ", ".join(missing) + ".")
        if any(len(data[field]) > MAX_LENGTH for field in ("name", "category", "condition")):
            raise EquipmentError(
                f"Name, category, and condition must be {MAX_LENGTH} characters or fewer.")
        # Explicit columns prevent a forged form from changing status or identity.
        connection.execute("""
            UPDATE equipment SET name = ?, category = ?, description = ?, condition = ?
            WHERE id = ?
        """, (data["name"], data["category"], data["description"],
              data["condition"], equipment_id))
        saved = get_record(connection, "equipment", equipment_id)
    return saved


def set_repair_status(equipment_id, status):
    """Mark an in-stock item under repair or release it after repair (Req 17).

    Use the existing 'maintenance' status, already understood by reservation
    and checkout services. Lock before reading to serialize with checkout and
    return operations. An active loan must be returned first; this prevents a
    later return from silently clearing a staff member's repair designation.
    Existing reservations and loans are preserved, never cancelled or deleted.
    """
    with transaction(_db_path()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        equipment = get_record(connection, "equipment", equipment_id)
        if equipment is None:
            raise EquipmentNotFound("That equipment item does not exist.")
        if status not in ("maintenance", "available"):
            raise EquipmentError("Choose under repair or available after repair.")
        active_loan = connection.execute("""
            SELECT 1 FROM loans WHERE equipment_id = ? AND status = 'checked_out'
        """, (equipment_id,)).fetchone()
        if active_loan or equipment["status"] == "checked_out":
            raise EquipmentError(
                "Record the equipment's return before changing its repair availability.")
        if status == "available":
            if equipment["status"] != "maintenance":
                raise EquipmentError("Only equipment under repair can be released from repair.")
            condition = equipment["condition"].strip().lower().replace(" ", "_")
            if condition in ("damaged", "needs_repair"):
                raise EquipmentError(
                    "Update the equipment condition after repair before marking it available.")
        connection.execute("UPDATE equipment SET status = ? WHERE id = ?",
                           (status, equipment_id))
        saved = get_record(connection, "equipment", equipment_id)
    return saved


def get_equipment_history(equipment_id, viewer):
    """Read reservation and loan records, newest activity first (Req 27).

    Staff see all activity and borrower names. Students see only their own
    records; guests see none. Filter before fetching so other students' records
    never reach their template. Maintenance history belongs to Requirement 33.
    Reservation dates use creation time; loans use their latest known event
    (return date, or checkout date when still active). IDs break date ties.
    """
    if viewer is None or viewer.get("role") not in ("staff", "student"):
        return []
    is_staff = viewer["role"] == "staff"
    # These SQL fragments are constants selected by a trusted account role;
    # equipment and student IDs are always bound parameters.
    student_column = ", u.name AS student_name" if is_staff else ""
    student_join = " JOIN users AS u ON u.id = h.user_id" if is_staff else ""
    owner_filter = "" if is_staff else " AND h.user_id = ?"
    parameters = (equipment_id,) if is_staff else (equipment_id, viewer["id"])
    with transaction(_db_path()) as connection:
        # Both reads share a snapshot, avoiding a mixed pre/post-return view.
        connection.execute("BEGIN")
        reservations = connection.execute(f"""
            SELECT 'Reservation' AS type, h.id, h.created_at AS activity_date,
                   h.pickup_date AS start_date, h.return_date AS end_date,
                   NULL AS actual_return_date, h.status{student_column}
            FROM reservations AS h{student_join}
            WHERE h.equipment_id = ?{owner_filter}
        """, parameters).fetchall()
        loans = connection.execute(f"""
            SELECT 'Loan' AS type, h.id,
                   COALESCE(h.actual_return_date, h.checkout_date) AS activity_date,
                   h.checkout_date AS start_date, h.due_date AS end_date,
                   h.actual_return_date, h.status{student_column}
            FROM loans AS h{student_join}
            WHERE h.equipment_id = ?{owner_filter}
        """, parameters).fetchall()
    history = [dict(row) for row in (*reservations, *loans)]
    return sorted(history, key=lambda row: (row["activity_date"], row["type"], row["id"]),
                  reverse=True)
```

## 2. src/campusgear/presentation/staff.py

Find this exact code:

```python
from ..business_logic.equipment_management import EquipmentError, register_equipment
```

Replace only that code with:

```python
from ..business_logic.equipment_management import (
    EquipmentError, EquipmentNotFound, get_equipment, get_equipment_history,
    register_equipment, set_repair_status, update_equipment,
)
```

Insert this block immediately before the existing Requirement 10 reservation-list section. Keep every existing route and comment.

```python
# ---------------------------------------------------------------------------
# Requirements 17 and 20: Repair availability and equipment editing
# Drafted with OpenAI Codex for Jake Crawford and John Pannell; pending review.
# ---------------------------------------------------------------------------

@staff_bp.route("/staff/equipment/<int:equipment_id>/edit", methods=["GET", "POST"])
@role_required(ROLE_STAFF)
def edit_equipment(equipment_id):
    """Edit descriptive information while preserving the item's identity/status."""
    if request.method == "POST" and not csrf_is_valid():
        abort(400)
    item = get_equipment(equipment_id)
    if item is None:
        abort(404)
    error = None
    if request.method == "POST":
        try:
            saved = update_equipment(equipment_id, request.form)
        except EquipmentNotFound:
            abort(404)
        except EquipmentError as err:
            error = str(err)
        else:
            flash(f'Equipment "{saved["name"]}" was updated.', "success")
            return redirect(url_for("site.equipment_details", equipment_id=equipment_id))
    return render_template(
        "edit_equipment.html", active_page="staff", item=item,
        form=request.form if request.method == "POST" else item, error=error,
    ), 400 if error else 200


@staff_bp.post("/staff/equipment/<int:equipment_id>/repair")
@role_required(ROLE_STAFF)
def repair_equipment(equipment_id):
    """Save repair availability; errors leave the saved item status unchanged."""
    if not csrf_is_valid():
        abort(400)
    try:
        saved = set_repair_status(equipment_id, request.form.get("status", ""))
    except EquipmentNotFound:
        abort(404)
    except EquipmentError as err:
        item = get_equipment(equipment_id)
        if item is None:
            abort(404)
        return render_template(
            "equipment_details.html", active_page="catalog", item=item,
            history=get_equipment_history(equipment_id, current_user()),
            error=str(err),
        ), 400
    message = ("marked unavailable while under repair"
               if saved["status"] == "maintenance" else "returned to available status")
    flash(f'Equipment "{saved["name"]}" was {message}.', "success")
    return redirect(url_for("site.equipment_details", equipment_id=equipment_id))
```

## 3. src/campusgear/routes.py

Find this exact code:

```python
from flask import Blueprint, render_template
```

Replace only that code with:

```python
from flask import Blueprint, abort, render_template
```

Find this exact code:

```python
from .business_logic.equipment_management import get_catalog
```

Replace only that code with:

```python
from .business_logic.equipment_management import (
    get_catalog, get_equipment, get_equipment_history,
)
from .business_logic.user_access import current_user
```

Insert this new route immediately before the existing About Page Route comments.

```python
# Requirement 27: drafted with OpenAI Codex for Jake Crawford and John
# Pannell; pending their review.
@site.get("/equipment/<int:equipment_id>")
def equipment_details(equipment_id):
    """Show public item details and history authorized for the current viewer.

    The business layer filters history before it reaches the template: staff
    see all records, students see only their own, and guests see no history.
    The viewer comes from the authenticated session, never request parameters.
    """
    item = get_equipment(equipment_id)
    if item is None:
        abort(404)
    return render_template(
        "equipment_details.html", active_page="catalog", item=item,
        history=get_equipment_history(equipment_id, current_user()), error=None,
    )
```

## 4. src/campusgear/presentation/static/css/styles.css

Append this block at the bottom. Leave all existing CSS and comments untouched.

```css
/* Requirements 17/20/27: details and wide history/catalog tables.
   Drafted by OpenAI Codex for Jake Crawford and John Pannell, Dec 1, 2026.
   Pending their review. */
.equipment-table-scroll { overflow-x: auto; margin-bottom: 24px; }
.equipment-table-scroll td { overflow-wrap: anywhere; }
.equipment-table-scroll td:last-child a { display: inline-block; margin: 4px 8px 4px 0; }
.equipment-facts { display: grid; grid-template-columns: minmax(95px, 140px) minmax(0, 1fr); gap: 10px 20px; margin: 24px 0; }
.equipment-facts dt { font-weight: 700; }
.equipment-facts dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.equipment-actions { margin: 24px 0; }
```

## 5. src/campusgear/presentation/templates/catalog.html

Keep the complete original documentation header and all template comments. Make these six small edits.

### A. Add the scrolling wrapper before the table

Find this exact code:

```html
      <table class="data-table">
```

Replace only that code with:

```html
      <div class="equipment-table-scroll" role="region" aria-label="Equipment catalog" tabindex="0">
      <table class="data-table">
```

### B. Update the table header

Find this exact code:

```html
          <tr><th>Name</th><th>Category</th><th>Description</th><th>Asset ID</th><th>Availability</th><th></th></tr>
```

Replace only that code with:

```html
          <tr><th>Name</th><th>Category</th><th>Description</th><th>Asset ID</th><th>Condition</th><th>Availability</th><th>Actions</th></tr>
```

### C. Display the saved condition after the asset ID

Find this exact code:

```html
            <td>{{ item.asset_id }}</td>
```

Replace only that code with:

```html
            <td>{{ item.asset_id }}</td>
            <td>{{ item.condition|replace('_', ' ') }}</td>
```

### D. Add the repair-status label

Find this exact code:

```html
              {% else %}
                <span class="status-badge status-unavailable">Unavailable ({{ item.status|replace('_', ' ') }})</span>
```

Replace only that code with:

```html
              {% elif item.status == 'maintenance' %}
                <span class="status-badge status-unavailable">Unavailable (under repair / maintenance)</span>
              {% else %}
                <span class="status-badge status-unavailable">Unavailable ({{ item.status|replace('_', ' ') }})</span>
```

### E. Add the details and staff-edit links to the final table cell

Find this exact code:

```html
            <td>
              {% if current_user and current_user.role == 'student' and item.status == 'available' %}
```

Replace only that code with:

```html
            <td>
              <a href="{{ url_for('site.equipment_details', equipment_id=item.id) }}"
                 aria-label="Details and history for {{ item.name }}">Details &amp; history</a>
              {% if current_user and current_user.role == 'staff' %}
                <a href="{{ url_for('staff.edit_equipment', equipment_id=item.id) }}"
                   aria-label="Edit {{ item.name }}">Edit</a>
              {% endif %}
              {% if current_user and current_user.role == 'student' and item.status == 'available' %}
```

### F. Close the scrolling wrapper after the table

Find this exact code:

```html
      </table>
```

Replace only that code with:

```html
      </table>
      </div>
```

## 6. tests/test_auth.py

Change only this first line of `PUBLIC_ENDPOINTS`. Keep the following line and every test/comment unchanged.

Find this exact code:

```python
PUBLIC_ENDPOINTS = {"static", "site.home", "site.catalog", "site.about",
```

Replace only that code with:

```python
PUBLIC_ENDPOINTS = {"static", "site.home", "site.catalog", "site.equipment_details", "site.about",
```

## 7. Create src/campusgear/presentation/templates/edit_equipment.html

This is a new file; paste its complete contents below.

```html
{#
Module Name: edit_equipment.html
Description: Staff form for editing name, category, description and condition
    (Requirement 20). Asset identity and repair availability are separate.
Inputs: item, form (saved/submitted values), error, csrf_token().
Outputs: CSRF-protected POST to staff.edit_equipment.
Attribution: Drafted by OpenAI Codex for Jake Crawford and John Pannell,
    December 1, 2026. Pending their review. Uses existing Flask/Jinja patterns.
#}
{% extends "base.html" %}
{% block title %}Edit Equipment{% endblock %}
{% block content %}
<section class="page-header">
  <div class="shell">
    <span class="eyebrow">CampusGear / Staff</span>
    <h1>Edit Equipment</h1>
    <p>{{ item.name }} &middot; Asset ID: {{ item.asset_id }}</p>
  </div>
</section>
<section class="section">
  <div class="shell">
    <div class="auth-card wide-card">
      {% if error %}<p class="alert alert-error" role="alert">{{ error }}</p>{% endif %}
      <form method="post" action="{{ url_for('staff.edit_equipment', equipment_id=item.id) }}">
        <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
        <div class="form-field">
          <label for="name">Equipment name</label>
          <input id="name" name="name" required maxlength="200" value="{{ form.get('name', '') }}">
        </div>
        <div class="form-field">
          <label for="category">Category</label>
          <input id="category" name="category" required maxlength="200" value="{{ form.get('category', '') }}">
        </div>
        <div class="form-field">
          <label for="description">Description</label>
          <textarea id="description" name="description" required>{{ form.get('description', '') }}</textarea>
        </div>
        <div class="form-field">
          <label for="condition">Condition</label>
          <input id="condition" name="condition" required maxlength="200" list="condition-options"
                 value="{{ form.get('condition', '') }}" aria-describedby="condition-help">
          <datalist id="condition-options">
            <option value="good">Good</option>
            <option value="damaged">Damaged</option>
            <option value="needs_repair">Needs repair</option>
          </datalist>
          <p id="condition-help">Describe the current condition. Changing condition does not change
            availability; manage repair availability on the equipment details page.</p>
        </div>
        <button type="submit" class="button button-primary">Save changes</button>
        <a class="button button-secondary" href="{{ url_for('site.equipment_details', equipment_id=item.id) }}">Cancel</a>
      </form>
    </div>
  </div>
</section>
{% endblock %}
```

## 8. Create src/campusgear/presentation/templates/equipment_details.html

This is a new file; paste its complete contents below.

```html
{#
Module Name: equipment_details.html
Description: Public equipment information, role-filtered reservation/loan
    history (Requirement 27), and staff repair controls (Requirement 17).
Inputs: item, history already filtered by the business layer, error,
    current_user and csrf_token().
Outputs: Equipment details, authorized activity records, and staff-only actions.
Attribution: Drafted by OpenAI Codex for Jake Crawford and John Pannell,
    December 1, 2026. Pending their review. Uses existing Flask/Jinja patterns.
#}
{% extends "base.html" %}
{% block title %}{{ item.name }} — Equipment Details{% endblock %}
{% block content %}
<section class="page-header">
  <div class="shell">
    <span class="eyebrow">CampusGear / Equipment</span>
    <h1>{{ item.name }}</h1>
    <p>Asset ID: {{ item.asset_id }}</p>
    <a href="{{ url_for('site.catalog') }}">Back to equipment catalog</a>
  </div>
</section>
<section class="section">
  <div class="shell">
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% for category, message in messages %}
        <p class="alert alert-{{ category }}" role="status">{{ message }}</p>
      {% endfor %}
    {% endwith %}
    {% if error %}<p class="alert alert-error" role="alert">{{ error }}</p>{% endif %}

    <h2>Equipment details</h2>
    <dl class="equipment-facts">
      <dt>Name</dt><dd>{{ item.name }}</dd>
      <dt>Asset ID</dt><dd>{{ item.asset_id }}</dd>
      <dt>Category</dt><dd>{{ item.category }}</dd>
      <dt>Description</dt><dd>{{ item.description }}</dd>
      <dt>Condition</dt><dd>{{ item.condition|replace('_', ' ') }}</dd>
      <dt>Availability</dt>
      <dd>
        {% if item.status == 'available' %}
          <span class="status-badge status-available">Available</span>
        {% elif item.status == 'maintenance' %}
          <span class="status-badge status-unavailable">Unavailable (under repair / maintenance)</span>
        {% else %}
          <span class="status-badge status-unavailable">Unavailable ({{ item.status|replace('_', ' ') }})</span>
        {% endif %}
      </dd>
    </dl>

    {% if current_user and current_user.role == 'staff' %}
      <div class="equipment-actions">
        <a class="button button-primary" href="{{ url_for('staff.edit_equipment', equipment_id=item.id) }}">Edit equipment</a>
      </div>
      <h2>Repair availability</h2>
      {% if item.status == 'checked_out' %}
        <p>Record the active loan's return before changing repair availability.</p>
        <a href="{{ url_for('staff.returns') }}">Record a return</a>
      {% else %}
        {% if item.status == 'maintenance' %}
          <p>Keep this item unavailable until repairs are complete. Update its condition if needed,
            then mark it available. Existing reservations remain on the schedule.</p>
        {% else %}
          <p>Mark this item unavailable while it is being repaired. Existing reservations stay on record.</p>
        {% endif %}
        <form method="post" action="{{ url_for('staff.repair_equipment', equipment_id=item.id) }}">
          <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
          <input type="hidden" name="status" value="{{ 'available' if item.status == 'maintenance' else 'maintenance' }}">
          <button type="submit" class="button button-secondary">
            {{ 'Mark available after repair' if item.status == 'maintenance' else 'Mark unavailable for repair' }}
          </button>
        </form>
      {% endif %}
    {% elif current_user and current_user.role == 'student' and item.status == 'available' %}
      <a class="button button-primary" href="{{ url_for('student.reserve_equipment', equipment_id=item.id) }}">Reserve equipment</a>
    {% endif %}

    <h2>Equipment history</h2>
    {% if not current_user %}
      <p>Sign in to view the equipment history available to your account.</p>
      <a href="{{ url_for('auth.login') }}">Sign in</a>
    {% else %}
      {% if current_user.role == 'staff' %}
        <p>Reservation and loan activity for this item, newest first.</p>
      {% else %}
        <p>Only your reservation and loan activity for this item is shown, newest first.</p>
      {% endif %}
      {% if history %}
        <div class="equipment-table-scroll" role="region" aria-label="Equipment activity history" tabindex="0">
          <table class="data-table">
            <thead>
              <tr>
                <th scope="col">Activity</th><th scope="col">Activity date</th>
                {% if current_user.role == 'staff' %}<th scope="col">Student</th>{% endif %}
                <th scope="col">Pickup / checkout</th><th scope="col">Expected return / due</th>
                <th scope="col">Returned</th><th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {% for event in history %}
                <tr>
                  <td>{{ event.type }} #{{ event.id }}</td>
                  <td>{{ event.activity_date }}</td>
                  {% if current_user.role == 'staff' %}<td>{{ event.student_name }}</td>{% endif %}
                  <td>{{ event.start_date }}</td><td>{{ event.end_date }}</td>
                  <td>{{ event.actual_return_date or '—' }}</td>
                  <td>{{ event.status|replace('_', ' ') }}</td>
                </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      {% elif current_user.role == 'staff' %}
        <p class="alert alert-info" role="status">No reservation or loan history for this equipment yet.</p>
      {% else %}
        <p class="alert alert-info" role="status">You have no reservation or loan history for this equipment yet.</p>
      {% endif %}
    {% endif %}
  </div>
</section>
{% endblock %}
```

## 9. Create tests/test_equipment_management.py

This is a new file; paste its complete contents below.

```python
"""Tests for Jake/John's Sprint 3 equipment work (Requirements 17, 20, 27).

Drafted with OpenAI Codex assistance on December 1, 2026; awaiting team review.
Uses temporary SQLite databases and real Flask requests to check persistence,
access control, safe editing, repair transitions, and private equipment history.
"""

from datetime import date

import pytest

from campusgear.business_logic.equipment_management import get_equipment_history
from campusgear.business_logic.loan_management import CheckoutError, check_out_equipment
from campusgear.business_logic.reservation_management import (
    ReservationError, create_reservation,
)
from campusgear.db import get_record, insert_record, transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login, logout


EDIT = {
    "name": "Updated Field Recorder",
    "category": "Audio Equipment",
    "description": "Portable recorder with replacement microphones.",
    "condition": "excellent",
}


@pytest.fixture
def managed_item(seeded_app):
    """An available item without the existing fixtures' active loans."""
    with transaction(seeded_app.config["DATABASE"]) as connection:
        return insert_record(
            connection, "equipment", asset_id="KU-AUDIO-003", name="Field Recorder",
            category="Audio", description="Recorder with microphones", condition="good",
        )


def saved_item(app, item_id):
    with transaction(app.config["DATABASE"]) as connection:
        return get_record(connection, "equipment", item_id)


def edit(client, item_id, **overrides):
    data = dict(EDIT, csrf_token=get_token(client))
    data.update(overrides)
    return client.post(f"/staff/equipment/{item_id}/edit", data=data)


def repair(client, item_id, status="maintenance", **overrides):
    data = {"status": status, "csrf_token": get_token(client)}
    data.update(overrides)
    return client.post(f"/staff/equipment/{item_id}/repair", data=data)


def test_staff_edit_persists_and_reaches_catalog_and_details(client, seeded_app, managed_item):
    login(client, STAFF)
    form = client.get(f"/staff/equipment/{managed_item}/edit")
    assert form.status_code == 200
    assert "Recorder with microphones" in form.get_data(as_text=True)
    assert edit(client, managed_item, name="  Updated Field Recorder  ").status_code == 302
    record = saved_item(seeded_app, managed_item)
    for field, value in EDIT.items():
        assert record[field] == value

    logout(client)
    login(client, STUDENT_A)
    for path in ("/catalog", f"/equipment/{managed_item}"):
        response = client.get(path)
        assert response.status_code == 200
        page = response.get_data(as_text=True)
        for value in EDIT.values():
            assert value in page
    logout(client)
    login(client, STAFF)
    assert EDIT["name"] in client.get(
        f"/staff/equipment/{managed_item}/edit").get_data(as_text=True)


def test_edit_cannot_change_identity_or_availability(client, seeded_app, managed_item):
    login(client, STAFF)
    assert repair(client, managed_item).status_code == 302
    assert edit(client, managed_item, asset_id="FORGED-ID", status="available",
                equipment_id=1, id=1).status_code == 302
    record = saved_item(seeded_app, managed_item)
    assert record["asset_id"] == "KU-AUDIO-003"
    assert record["status"] == "maintenance"
    assert record["name"] == EDIT["name"]
    assert saved_item(seeded_app, 1)["name"] == "Raspberry Pi Kit"


@pytest.mark.parametrize("field", ["name", "category", "description", "condition"])
def test_empty_edit_field_rejected_without_partial_save(client, seeded_app, managed_item, field):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    response = edit(client, managed_item, **{field: "   "})
    assert response.status_code == 400
    assert saved_item(seeded_app, managed_item) == before
    # Valid fields stay in the rejected form so staff can correct the missing one.
    preserved_field = "category" if field == "name" else "name"
    assert EDIT[preserved_field] in response.get_data(as_text=True)


@pytest.mark.parametrize("field", ["name", "category", "condition"])
def test_overlong_edit_field_rejected(client, seeded_app, managed_item, field):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    assert edit(client, managed_item, **{field: "x" * 201}).status_code == 400
    assert saved_item(seeded_app, managed_item) == before


def test_saved_equipment_text_is_escaped(client, managed_item):
    login(client, STAFF)
    dangerous = "<script>alert('equipment')</script>"
    assert edit(client, managed_item, description=dangerous).status_code == 302
    for path in ("/catalog", f"/equipment/{managed_item}",
                 f"/staff/equipment/{managed_item}/edit"):
        page = client.get(path).get_data(as_text=True)
        assert dangerous not in page
        assert "&lt;script&gt;" in page


@pytest.mark.parametrize("token", ["", "incorrect-token"])
def test_equipment_writes_require_valid_csrf(client, seeded_app, managed_item, token):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    assert edit(client, managed_item, csrf_token=token).status_code == 400
    assert repair(client, managed_item, csrf_token=token).status_code == 400
    assert saved_item(seeded_app, managed_item) == before


def test_guest_cannot_open_edit_or_submit_equipment_changes(client, seeded_app, managed_item):
    before = saved_item(seeded_app, managed_item)
    assert client.get(f"/staff/equipment/{managed_item}/edit").status_code == 302
    assert edit(client, managed_item).status_code == 302
    assert repair(client, managed_item).status_code == 302
    assert saved_item(seeded_app, managed_item) == before


def test_student_cannot_edit_or_change_repairs_even_with_forged_role(client, seeded_app, managed_item):
    login(client, STUDENT_A)
    before = saved_item(seeded_app, managed_item)
    assert client.get(f"/staff/equipment/{managed_item}/edit?role=staff").status_code == 403
    assert edit(client, managed_item, role="staff", user_id=3).status_code == 403
    assert repair(client, managed_item, role="staff", user_id=3).status_code == 403
    assert saved_item(seeded_app, managed_item) == before
    page = client.get(f"/equipment/{managed_item}").get_data(as_text=True)
    assert f"/staff/equipment/{managed_item}/edit" not in page
    assert f"/staff/equipment/{managed_item}/repair" not in page


def test_missing_equipment_returns_404(client):
    assert client.get("/equipment/99999").status_code == 404
    login(client, STAFF)
    assert client.get("/staff/equipment/99999/edit").status_code == 404
    assert edit(client, 99999).status_code == 404
    assert repair(client, 99999).status_code == 404


def test_catalog_links_to_details_and_staff_edit_controls(client, managed_item):
    page = client.get("/catalog").get_data(as_text=True)
    assert f"/equipment/{managed_item}" in page
    assert f"/staff/equipment/{managed_item}/edit" not in page
    login(client, STAFF)
    page = client.get("/catalog").get_data(as_text=True)
    assert f"/staff/equipment/{managed_item}/edit" in page
    assert "/catalog" in client.get("/staff").get_data(as_text=True)


def test_repair_status_persists_and_no_longer_counts_as_available(client, seeded_app, managed_item):
    login(client, STAFF)
    assert "1 of 3 items available" in client.get("/catalog").get_data(as_text=True)
    assert repair(client, managed_item).status_code == 302
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert "0 of 3 items available" in client.get("/catalog").get_data(as_text=True)
    assert "repair" in client.get(f"/equipment/{managed_item}").get_data(as_text=True).lower()
    logout(client)
    login(client, STAFF)
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert repair(client, managed_item).status_code == 302  # Safe repeated submission.
    assert repair(client, managed_item, status="available").status_code == 302
    assert saved_item(seeded_app, managed_item)["status"] == "available"
    assert "1 of 3 items available" in client.get("/catalog").get_data(as_text=True)


@pytest.mark.parametrize("status", ["", "reserved", "checked_out", "repaired", "MAINTENANCE"])
def test_repair_endpoint_rejects_arbitrary_status(client, seeded_app, managed_item, status):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    assert repair(client, managed_item, status=status).status_code == 400
    assert saved_item(seeded_app, managed_item) == before


def test_repair_completion_does_not_make_unrepaired_item_available(client, seeded_app, managed_item):
    login(client, STAFF)
    assert repair(client, managed_item, status="available").status_code == 400
    assert edit(client, managed_item, condition="needs_repair").status_code == 302
    assert repair(client, managed_item).status_code == 302
    assert repair(client, managed_item, status="available").status_code == 400
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert edit(client, managed_item, condition="good").status_code == 302
    # Editing condition alone must not silently clear the maintenance status.
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert repair(client, managed_item, status="available").status_code == 302


@pytest.mark.parametrize("stored_status", ["checked_out", "available", "maintenance"])
def test_active_loan_cannot_be_overwritten_by_repair_controls(client, seeded_app, stored_status):
    login(client, STAFF)
    with transaction(seeded_app.config["DATABASE"]) as connection:
        connection.execute("UPDATE equipment SET status = ? WHERE id = 1", (stored_status,))
    before = saved_item(seeded_app, 1)
    for desired in ("maintenance", "available"):
        assert repair(client, 1, status=desired).status_code == 400
        assert saved_item(seeded_app, 1) == before
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert get_record(connection, "loans", 1)["status"] == "checked_out"


def test_maintenance_blocks_booking_and_checkout_then_restores_booking(client, seeded_app, managed_item):
    login(client, STAFF)
    assert repair(client, managed_item).status_code == 302
    with seeded_app.app_context():
        with pytest.raises(ReservationError):
            create_reservation(1, managed_item, "2030-01-10", "2030-01-12",
                               today=date(2030, 1, 1))
        with pytest.raises(CheckoutError):
            check_out_equipment({"checkout_type": "direct", "student_id": 1,
                                 "equipment_id": managed_item,
                                 "checkout_date": "2030-01-10", "due_date": "2030-01-12"})
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM reservations WHERE equipment_id = ?",
                                  (managed_item,)).fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM loans WHERE equipment_id = ?",
                                  (managed_item,)).fetchone()[0] == 0
    assert repair(client, managed_item, status="available").status_code == 302
    with seeded_app.app_context():
        reservation_id = create_reservation(1, managed_item, "2030-01-10", "2030-01-12",
                                            today=date(2030, 1, 1))
        check_out_equipment({"checkout_type": "reservation", "reservation_id": reservation_id,
                             "checkout_date": "2030-01-10", "due_date": "2030-01-12"})
    assert saved_item(seeded_app, managed_item)["status"] == "checked_out"


def test_repair_preserves_existing_reservation_and_its_checkout_rules(client, seeded_app, managed_item):
    with transaction(seeded_app.config["DATABASE"]) as connection:
        reservation_id = insert_record(connection, "reservations", user_id=1,
                                       equipment_id=managed_item, pickup_date="2030-01-10",
                                       return_date="2030-01-12")
    login(client, STAFF)
    assert repair(client, managed_item).status_code == 302
    checkout_form = {"checkout_type": "reservation", "reservation_id": reservation_id,
                     "checkout_date": "2030-01-10", "due_date": "2030-01-12"}
    with seeded_app.app_context(), pytest.raises(CheckoutError):
        check_out_equipment(checkout_form)
    assert repair(client, managed_item, status="available").status_code == 302
    with seeded_app.app_context():
        with pytest.raises(CheckoutError):
            check_out_equipment({"checkout_type": "direct", "student_id": 2,
                                 "equipment_id": managed_item,
                                 "checkout_date": "2030-01-10", "due_date": "2030-01-12"})
        check_out_equipment(checkout_form)
    with transaction(seeded_app.config["DATABASE"]) as connection:
        reservation = get_record(connection, "reservations", reservation_id)
        assert reservation["user_id"] == 1
        assert reservation["status"] == "checked_out"


@pytest.fixture
def history_item(seeded_app, managed_item):
    """Two students share item history; seeded item 2 remains unrelated."""
    with transaction(seeded_app.config["DATABASE"]) as connection:
        for user_id, month, state in ((1, "01", "reserved"), (2, "02", "cancelled")):
            reservation_id = insert_record(
                connection, "reservations", user_id=user_id, equipment_id=managed_item,
                pickup_date=f"2030-{month}-11", return_date=f"2030-{month}-12", status=state)
            connection.execute("UPDATE reservations SET created_at = ? WHERE id = ?",
                               (f"2030-{month}-01T12:00:00.000Z", reservation_id))
        for user_id, month in ((1, "04"), (2, "05")):
            insert_record(connection, "loans", user_id=user_id, equipment_id=managed_item,
                          checkout_date=f"2026-{month}-01", due_date=f"2026-{month}-04",
                          actual_return_date=f"2026-{month}-03", status="returned")
    return managed_item


def test_staff_history_contains_both_users_and_only_selected_equipment(client, history_item):
    login(client, STAFF)
    page = client.get(f"/equipment/{history_item}").get_data(as_text=True)
    for expected in ("KU-AUDIO-003", "Field Recorder", "2030-01-11", "2030-02-11",
                     "2026-04-03", "2026-05-03", "Student A", "Student B",
                     "Reservation", "Loan"):
        assert expected in page
    assert "Camera Kit" not in page
    assert "KU-002" not in page
    assert "2026-11-03" not in page
    assert "password_hash" not in page


@pytest.mark.parametrize("account,own_date,hidden_date,own_return,hidden_return", [
    (STUDENT_A, "2030-01-11", "2030-02-11", "2026-04-03", "2026-05-03"),
    (STUDENT_B, "2030-02-11", "2030-01-11", "2026-05-03", "2026-04-03"),
])
def test_student_history_ignores_forged_role_and_user_ids(
        client, history_item, account, own_date, hidden_date, own_return, hidden_return):
    login(client, account)
    page = client.get(f"/equipment/{history_item}?role=staff&user_id=3").get_data(as_text=True)
    assert own_date in page and own_return in page
    assert hidden_date not in page and hidden_return not in page
    other = STUDENT_B if account == STUDENT_A else STUDENT_A
    assert other[0] not in page
    assert other[1] not in page


def test_guest_can_read_details_but_not_history(client, history_item):
    response = client.get(f"/equipment/{history_item}?role=staff&user_id=3")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "KU-AUDIO-003" in page and "Recorder with microphones" in page
    for private in ("Student A", "Student B", "2030-01-11", "2030-02-11",
                    "2026-04-03", "2026-05-03"):
        assert private not in page


def test_history_newest_first_and_safe_projection(seeded_app, history_item):
    with seeded_app.app_context():
        staff_history = get_equipment_history(history_item, {"id": 3, "role": "staff"})
        student_history = get_equipment_history(history_item, {"id": 1, "role": "student"})
        assert get_equipment_history(history_item, None) == []
    assert len(staff_history) == 4
    dates = [event["activity_date"] for event in staff_history]
    assert dates == sorted(dates, reverse=True)
    assert {event["type"] for event in staff_history} == {"Reservation", "Loan"}
    assert {event["student_name"] for event in staff_history} == {"Student A", "Student B"}
    assert len(student_history) == 2
    for event in student_history:
        assert "student_name" not in event
        assert "email" not in event
        assert "password_hash" not in event


def test_history_empty_state_and_item_isolation(client, managed_item, seeded_app):
    login(client, STAFF)
    page = client.get(f"/equipment/{managed_item}").get_data(as_text=True).lower()
    assert "no " in page and "history" in page
    with seeded_app.app_context():
        assert get_equipment_history(managed_item, {"id": 3, "role": "staff"}) == []
    logout(client)
    login(client, STUDENT_A)
    # The other student's item is still viewable, with no private borrowing dates.
    page = client.get("/equipment/2").get_data(as_text=True)
    assert "Camera Kit" in page
    assert "Student B" not in page
    assert "2026-11-10" not in page
```

## Run and check

With your virtual environment activated, run these from the project root:

```bash
python -m pytest -q
python app.py
```

Open `http://127.0.0.1:5000`. Sign in as staff, select **View inventory**, then
**Details & history**. Use the repair button, edit link, and history page.
A new available item is easiest for the repair demonstration; seeded items
begin checked out and must first be returned.

No database reset or migration is needed. Nothing has been pushed to GitHub.
