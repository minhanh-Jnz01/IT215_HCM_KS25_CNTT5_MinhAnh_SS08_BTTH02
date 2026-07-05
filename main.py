import re
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI()

assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]


class Asset(BaseModel):
    serial_number: str
    model: str
    stock_available: int
    status: str


class Allocation(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int
    start_date: str
    duration_months: int


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail
        }
    )


def find_asset(asset_id: int):
    for asset in assets:
        if asset["id"] == asset_id:
            return asset
    return None


def validate_asset(data: Asset, asset_id: int = None):
    if len(data.model.strip()) < 2 or len(data.model.strip()) > 255:
        raise HTTPException(status_code=400, detail="Model length must be between 2 and 255 characters")

    if data.stock_available < 0:
        raise HTTPException(status_code=400, detail="Stock available must be greater than or equal to 0")

    if data.status not in ["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]:
        raise HTTPException(status_code=400, detail="Invalid status")

    for asset in assets:
        if asset["serial_number"].lower() == data.serial_number.lower():
            if asset_id is None or asset["id"] != asset_id:
                raise HTTPException(status_code=400, detail="Serial number already exists")


@app.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(data: Asset):
    validate_asset(data)

    new_asset = {
        "id": assets[-1]["id"] + 1 if assets else 1,
        "serial_number": data.serial_number,
        "model": data.model,
        "stock_available": data.stock_available,
        "status": data.status
    }

    assets.append(new_asset)

    return {
        "success": True,
        "data": new_asset
    }


@app.get("/assets")
def get_assets(keyword: str = None, status_filter: str = None, min_stock: int = None):
    result = assets

    if keyword:
        keyword = keyword.lower()
        result = [
            a for a in result
            if keyword in a["serial_number"].lower() or keyword in a["model"].lower()
        ]

    if status_filter:
        result = [
            a for a in result
            if a["status"] == status_filter
        ]

    if min_stock is not None:
        result = [
            a for a in result
            if a["stock_available"] >= min_stock
        ]

    return {
        "success": True,
        "data": result
    }


@app.get("/assets/{asset_id}")
def get_asset(asset_id: int):
    asset = find_asset(asset_id)

    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    return {
        "success": True,
        "data": asset
    }


@app.put("/assets/{asset_id}")
def update_asset(asset_id: int, data: Asset):
    asset = find_asset(asset_id)

    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    validate_asset(data, asset_id)

    asset["serial_number"] = data.serial_number
    asset["model"] = data.model
    asset["stock_available"] = data.stock_available
    asset["status"] = data.status

    return {
        "success": True,
        "data": asset
    }


@app.delete("/assets/{asset_id}")
def delete_asset(asset_id: int):
    for i in range(len(assets)):
        if assets[i]["id"] == asset_id:
            deleted = assets.pop(i)
            return {
                "success": True,
                "data": deleted
            }

    raise HTTPException(status_code=404, detail="Asset not found")


@app.post("/allocations", status_code=status.HTTP_201_CREATED)
def create_allocation(data: Allocation):
    asset = find_asset(data.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    if asset["status"] != "READY":
        raise HTTPException(status_code=400, detail="Asset is not ready for allocation")

    if data.allocated_quantity <= 0:
        raise HTTPException(status_code=400, detail="Allocated quantity must be greater than 0")

    if data.allocated_quantity > asset["stock_available"]:
        raise HTTPException(status_code=400, detail="Allocated quantity exceeds stock available")

    email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    if not re.match(email_regex, data.employee_email):
        raise HTTPException(status_code=400, detail="Invalid employee email format")

    if data.duration_months < 1 or data.duration_months > 12:
        raise HTTPException(status_code=400, detail="Duration months must be between 1 and 12")

    try:
        datetime.strptime(data.start_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid start date format, use YYYY-MM-DD")

    asset["stock_available"] -= data.allocated_quantity

    new_allocation = {
        "id": allocations[-1]["id"] + 1 if allocations else 1,
        "asset_id": data.asset_id,
        "employee_email": data.employee_email,
        "allocated_quantity": data.allocated_quantity,
        "start_date": data.start_date,
        "duration_months": data.duration_months
    }

    allocations.append(new_allocation)

    return {
        "success": True,
        "data": new_allocation
    }


@app.get("/allocations")
def get_allocations():
    return {
        "success": True,
        "data": allocations
    }