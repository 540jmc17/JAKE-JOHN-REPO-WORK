from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from ..business_logic.equipment_management import (
    EquipmentError,
    EquipmentNotFound,
    get_equipment,
    get_equipment_history,
    register_equipment,
    set_repair_status,
    update_equipment,
)

from ..business_logic.loan_management import (
    CheckoutError,
    ReturnError,
    RETURN_CONDITIONS,
    check_out_equipment,
    checkout_options,
    return_equipment,
    return_options,
)

from ..business_logic.reservation_management import (
    get_reservations_for_user,
)

from ..business_logic.user_access import (
    csrf_is_valid,
    current_user,
    role_required,
)

from ..config import ROLE_STAFF

# Requirements 17/20 drafted with OpenAI Codex for
# Jake Crawford and John Pannell. Pending their review.

staff_bp = Blueprint("staff", __name__)


@staff_bp.get("/staff")
@role_required(ROLE_STAFF)
def staff_home():
    return render_template(
        "staff_home.html",
        active_page="staff",
        user=current_user(),
    )


@staff_bp.get("/staff/equipment/new")
@role_required(ROLE_STAFF)
def new_equipment():
    return render_template(
        "register_equipment.html",
        active_page="staff",
        user=current_user(),
        form={},
        error=None,
    )


@staff_bp.post("/staff/equipment/new")
@role_required(ROLE_STAFF)
def create_equipment():
    if not csrf_is_valid():
        abort(400)

    try:
        register_equipment(request.form)

    except EquipmentError as err:
        return render_template(
            "register_equipment.html",
            active_page="staff",
            user=current_user(),
            form=request.form,
            error=str(err),
        ), 400

    flash(
        f'Equipment "{request.form.get("name", "").strip()}" '
        "was registered.",
        "success",
    )

    return redirect(url_for("site.catalog"))


# Requirement 17: Staff repair availability.
@staff_bp.post("/staff/equipment/<int:equipment_id>/repair")
@role_required(ROLE_STAFF)
def repair_equipment(equipment_id):
    if not csrf_is_valid():
        abort(400)

    try:
        saved = set_repair_status(
            equipment_id,
            request.form.get("status", ""),
        )

    except EquipmentNotFound:
        abort(404)

    except EquipmentError as err:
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
            error=str(err),
        ), 400

    message = (
        "marked unavailable while under repair"
        if saved["status"] == "maintenance"
        else "returned to available status"
    )

    flash(
        f'Equipment "{saved["name"]}" was {message}.',
        "success",
    )

    return redirect(
        url_for(
            "site.equipment_details",
            equipment_id=equipment_id,
        )
    )


# Requirement 20: Staff equipment editing.
@staff_bp.route(
    "/staff/equipment/<int:equipment_id>/edit",
    methods=["GET", "POST"],
)
@role_required(ROLE_STAFF)
def edit_equipment(equipment_id):
    if request.method == "POST" and not csrf_is_valid():
        abort(400)

    item = get_equipment(equipment_id)

    if item is None:
        abort(404)

    error = None

    if request.method == "POST":
        try:
            saved = update_equipment(
                equipment_id, request.form
            )

        except EquipmentNotFound:
            abort(404)

        except EquipmentError as err:
            error = str(err)

        else:
            flash(
                f'Equipment "{saved["name"]}" was updated.',
                "success",
            )

            return redirect(
                url_for(
                    "site.equipment_details",
                    equipment_id=equipment_id,
                )
            )

    return render_template(
        "edit_equipment.html",
        active_page="staff",
        item=item,
        form=request.form if request.method == "POST" else item,
        error=error,
    ), 400 if error else 200


@staff_bp.get("/staff/reservations")
@role_required(ROLE_STAFF)
def staff_reservations():
    reservations = get_reservations_for_user(
        current_user()["id"], "staff"
    )

    return render_template(
        "reservations.html",
        active_page="staff",
        user=current_user(),
        reservations=reservations,
        is_staff=True,
    )


@staff_bp.route("/staff/checkout", methods=["GET", "POST"])
@role_required(ROLE_STAFF)
def checkout():
    error = None

    if request.method == "POST":
        if not csrf_is_valid():
            abort(400)

        try:
            check_out_equipment(request.form)

        except CheckoutError as err:
            error = str(err)

        else:
            flash("Equipment checked out.", "success")
            return redirect(url_for("staff.checkout"))

    reservations, students, items = checkout_options()

    page = render_template(
        "checkout.html",
        active_page="staff",
        error=error,
        reservations=reservations,
        students=students,
        items=items,
    )

    return page, 400 if error else 200


@staff_bp.route("/staff/returns", methods=["GET", "POST"])
@role_required(ROLE_STAFF)
def returns():
    error = None

    if request.method == "POST":
        if not csrf_is_valid():
            abort(400)

        try:
            saved = return_equipment(request.form)

        except ReturnError as err:
            error = str(err)

        else:
            flash(
                f"Equipment return recorded. "
                f"{saved['equipment_name']} "
                f"({saved['asset_id']}) was returned on "
                f"{saved['return_date']}.",
                "success",
            )

            return redirect(url_for("staff.returns"))

    page = render_template(
        "returns.html",
        active_page="staff",
        error=error,
        loans=return_options(),
        conditions=RETURN_CONDITIONS,
        form=request.form if request.method == "POST" else {},
    )

    return page, 400 if error else 200
