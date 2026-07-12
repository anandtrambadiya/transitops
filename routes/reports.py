from flask import Blueprint, render_template, request, Response
from models import db, Vehicle, Driver, Trip, FuelLog, Expense, MaintenanceLog, TripStatus, DriverStatus
from permissions import require_role, current_role, current_user_name
import csv
import io
from datetime import date, timedelta

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/")
@require_role("reports")
def reports():
    # Vehicle performance report
    vehicles = Vehicle.query.all()

    # Driver performance
    drivers = Driver.query.all()

    # Fleet utilization
    total_v   = len(vehicles)
    on_trip_v = sum(1 for v in vehicles if v.status == "on_trip")
    fleet_util = round(on_trip_v / total_v * 100, 1) if total_v > 0 else 0

    # Completed trips for stats
    completed_trips = Trip.query.filter_by(status=TripStatus.COMPLETED).all()
    total_revenue  = sum(t.revenue or 0 for t in completed_trips)
    total_fuel_cost = sum(v.total_fuel_cost for v in vehicles)
    total_maint_cost = sum(v.total_maintenance_cost for v in vehicles)
    total_op_cost   = total_fuel_cost + total_maint_cost

    # Fuel efficiency per vehicle
    vehicle_stats = []
    for v in vehicles:
        fuel_l = v.total_fuel_liters
        dist   = v.total_distance_km
        eff    = round(dist / fuel_l, 2) if fuel_l > 0 else 0
        trips_done = v.trips.filter_by(status=TripStatus.COMPLETED).count()
        vehicle_stats.append({
            "vehicle": v,
            "trips_done": trips_done,
            "total_distance": dist,
            "fuel_liters": fuel_l,
            "fuel_efficiency": eff,
            "op_cost": v.total_operational_cost,
            "revenue": v.total_revenue,
            "roi": v.roi,
        })

    # Sort by revenue descending
    vehicle_stats.sort(key=lambda x: x["revenue"], reverse=True)

    # Driver performance stats
    driver_stats = []
    for d in drivers:
        trips_done = d.trips.filter_by(status=TripStatus.COMPLETED).count()
        cancelled  = d.trips.filter_by(status=TripStatus.CANCELLED).count()
        driver_stats.append({
            "driver": d,
            "trips_done": trips_done,
            "cancelled": cancelled,
            "safety_score": d.safety_score,
        })
    driver_stats.sort(key=lambda x: x["trips_done"], reverse=True)

    # Monthly trip chart data (last 6 months)
    months = []
    month_trips = []
    today = date.today()
    for i in range(5, -1, -1):
        m_start = date(today.year, today.month, 1) - timedelta(days=i*30)
        m_end   = m_start + timedelta(days=30)
        count   = Trip.query.filter(
            Trip.created_at >= m_start,
            Trip.created_at < m_end,
            Trip.status == TripStatus.COMPLETED
        ).count()
        months.append(m_start.strftime("%b"))
        month_trips.append(count)

    return render_template("reports/index.html",
        active_page="reports",
        role=current_role(),
        user_name=current_user_name(),
        fleet_util=fleet_util,
        total_vehicles=total_v,
        total_revenue=total_revenue,
        total_op_cost=total_op_cost,
        total_trips=len(completed_trips),
        vehicle_stats=vehicle_stats,
        driver_stats=driver_stats,
        months=months,
        month_trips=month_trips,
    )


@reports_bp.route("/export/vehicles")
@require_role("reports")
def export_vehicles():
    vehicles = Vehicle.query.all()
    output   = io.StringIO()
    writer   = csv.writer(output)

    writer.writerow(["ID", "Reg No", "Name", "Model", "Type", "Max Load (kg)",
                     "Odometer (km)", "Acquisition Cost", "Status", "Region",
                     "Total Fuel Cost", "Total Maint Cost", "Op Cost", "Revenue", "ROI %"])
    for v in vehicles:
        writer.writerow([
            v.id, v.registration_number, v.name, v.model or "", v.vehicle_type,
            v.max_load_kg, v.odometer_km, v.acquisition_cost, v.status, v.region or "",
            round(v.total_fuel_cost, 2), round(v.total_maintenance_cost, 2),
            round(v.total_operational_cost, 2), round(v.total_revenue, 2), v.roi
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=vehicles_report.csv"}
    )


@reports_bp.route("/export/trips")
@require_role("reports")
def export_trips():
    trips  = Trip.query.order_by(Trip.created_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["Trip ID", "Vehicle", "Driver", "Source", "Destination",
                     "Cargo (kg)", "Planned Dist (km)", "Actual Dist (km)",
                     "Fuel (L)", "Efficiency (km/L)", "Revenue", "Status",
                     "Dispatched At", "Completed At"])
    for t in trips:
        writer.writerow([
            t.id,
            t.vehicle.name if t.vehicle else "",
            t.driver.name if t.driver else "",
            t.source, t.destination,
            t.cargo_weight_kg, t.planned_distance_km,
            t.actual_distance_km or "",
            t.fuel_consumed_l or "",
            t.fuel_efficiency or "",
            t.revenue or 0,
            t.status,
            t.dispatched_at.strftime("%Y-%m-%d %H:%M") if t.dispatched_at else "",
            t.completed_at.strftime("%Y-%m-%d %H:%M") if t.completed_at else "",
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=trips_report.csv"}
    )