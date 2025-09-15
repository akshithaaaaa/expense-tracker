from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from database import Base, engine, SessionLocal
from models import Expense
from pydantic import BaseModel
from typing import List, Dict
from datetime import datetime, date
from fastapi.middleware.cors import CORSMiddleware

# Create tables in the database (if they don't exist)
Base.metadata.create_all(bind=engine)

app = FastAPI()

# CORS middleware to allow frontend to communicate with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency to get a DB session for each request
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Pydantic Schemas (for request/response validation) ---

class ExpenseBase(BaseModel):
    description: str
    amount: float
    category: str
    date: date

class ExpenseCreate(ExpenseBase):
    pass

class ExpenseResponse(ExpenseBase):
    id: int

    class Config:
        orm_mode = True

class CategorySummary(BaseModel):
    category: str
    total: float

# --- API Endpoints ---

@app.post("/expenses/", response_model=ExpenseResponse)
def create_expense(expense: ExpenseCreate, db: Session = Depends(get_db)):
    """Create a new expense."""
    db_expense = Expense(**expense.dict())
    db.add(db_expense)
    db.commit()
    db.refresh(db_expense)
    return db_expense

@app.get("/expenses/", response_model=List[ExpenseResponse])
def read_expenses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Retrieve all expenses, sorted by most recent date."""
    expenses = db.query(Expense).order_by(Expense.date.desc()).offset(skip).limit(limit).all()
    return expenses

@app.put("/expenses/{expense_id}", response_model=ExpenseResponse)
def update_expense(expense_id: int, expense: ExpenseCreate, db: Session = Depends(get_db)):
    """Update an existing expense."""
    db_expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if db_expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    
    for key, value in expense.dict().items():
        setattr(db_expense, key, value)
        
    db.commit()
    db.refresh(db_expense)
    return db_expense

@app.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    """Delete an expense."""
    db_expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if db_expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    
    db.delete(db_expense)
    db.commit()
    return

@app.get("/summary/by-category", response_model=List[CategorySummary])
def get_summary_by_category(db: Session = Depends(get_db)):
    """Get a summary of total spending per category for the current month."""
    today = date.today()
    results = (
        db.query(
            Expense.category,
            func.sum(Expense.amount).label("total")
        )
        .filter(extract('month', Expense.date) == today.month, extract('year', Expense.date) == today.year)
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount).desc())
        .all()
    )
    return results

@app.get("/categories/", response_model=List[str])
def get_categories(db: Session = Depends(get_db)):
    """Get a list of all unique categories used."""
    categories = db.query(Expense.category).distinct().all()
    return [c[0] for c in categories]