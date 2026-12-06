from dataclasses import dataclass

@dataclass
class Employee:
    employee_id: int
    employee_name: str
    pod_id: int
    is_pod_lead: bool = False

@dataclass
class Pod:
    pod_id: int
    pod_name: str
    pod_lead_id: int | None = None

@dataclass
class Brand:
    brand_id: int
    brand_name: str

@dataclass
class Process:
    process_id: int
    process_name: str
