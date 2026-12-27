"""O*NET 31.1 career profiles, synthetic training data and MLP inference."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from .errors import (
    CareerDatasetError,
    CareerModelNotLoadedError,
    CareerPredictionError,
    CareerValidationError,
)

logger = logging.getLogger("career_recommender")

ROOT = Path(__file__).resolve().parent.parent
CAREER_MODEL_PATH = ROOT / "models" / "career_recommender.joblib"
CAREER_METRICS_PATH = ROOT / "data" / "career_metrics.json"

CAREER_MODEL_NOT_LOADED_MESSAGE = (
    "The career recommendation model is not loaded. "
    "Train it with step9_train_career_model.py first."
)
SCORE_NOTE = (
    "Match scores are the neural network's softmax outputs for your selected profile "
    "across the supported O*NET occupations. They measure profile similarity, not your "
    "chance of success, employment, or earnings."
)
TOP_K = 5
SKILL_MATCH_THRESHOLD = 0.6
ABILITY_MATCH_THRESHOLD = 0.6
INTEREST_MATCH_THRESHOLD = 0.6
SUBJECT_MATCH_THRESHOLD = 0.55

ONET_FILES = {
    "occupations": "occupation_data.csv",
    "essential_skills": "essential_skills.csv",
    "transferable_skills": "transferable_skills.csv",
    "abilities": "abilities.csv",
    "interests": "career_interest_types.csv",
    "software": "software_skills.csv",
}

REQUIRED_COLUMNS = {
    "occupations": {"O*NET-SOC Code", "Title", "Description"},
    "essential_skills": {
        "O*NET-SOC Code",
        "Element ID",
        "Element Name",
        "Scale ID",
        "Data Value",
        "Recommend Suppress",
        "Not Relevant",
    },
    "transferable_skills": {
        "O*NET-SOC Code",
        "Element ID",
        "Element Name",
        "Scale ID",
        "Data Value",
        "Recommend Suppress",
        "Not Relevant",
    },
    "abilities": {
        "O*NET-SOC Code",
        "Element ID",
        "Element Name",
        "Scale ID",
        "Data Value",
        "Recommend Suppress",
        "Not Relevant",
    },
    "interests": {
        "O*NET-SOC Code",
        "Element ID",
        "Element Name",
        "Scale ID",
        "Data Value",
    },
    "software": {
        "O*NET-SOC Code",
        "Workplace Example",
        "Element ID",
        "Element Name",
        "Hot Technology",
    },
}

RIASEC = [
    "Realistic",
    "Investigative",
    "Artistic",
    "Social",
    "Enterprising",
    "Conventional",
]

RIASEC_DESCRIPTIONS = {
    "Realistic": "Hands-on, practical work with tools, machines, materials, or the outdoors.",
    "Investigative": "Researching, analyzing, and solving problems in science, data, or technology.",
    "Artistic": "Creative work with ideas, design, writing, visual arts, or performance.",
    "Social": "Teaching, helping, counseling, or caring for other people.",
    "Enterprising": "Leading, persuading, and building businesses or projects.",
    "Conventional": "Organizing, tracking, and managing data, records, and procedures.",
}

SUBJECT_SIGNALS: dict[str, tuple[tuple[str, str], ...]] = {
    "Mathematics": (
        ("essential", "Mathematics"),
        ("ability", "Mathematical Reasoning"),
        ("ability", "Number Facility"),
    ),
    "Science": (
        ("essential", "Science"),
        ("ability", "Deductive Reasoning"),
        ("ability", "Inductive Reasoning"),
        ("ability", "Information Ordering"),
        ("interest", "Investigative"),
    ),
    "Language & Communication": (
        ("essential", "Reading Comprehension"),
        ("essential", "Writing"),
        ("essential", "Speaking"),
        ("ability", "Oral Comprehension"),
        ("ability", "Written Comprehension"),
        ("ability", "Oral Expression"),
        ("ability", "Written Expression"),
    ),
    "Technology & Computing": (
        ("transferable", "Programming"),
        ("transferable", "Technology Design"),
        ("transferable", "Systems Analysis"),
        ("transferable", "Troubleshooting"),
        ("transferable", "Installation"),
        ("transferable", "Equipment Selection"),
        ("transferable", "Operations Monitoring"),
        ("transferable", "Quality Control Analysis"),
        ("ability", "Visualization"),
    ),
    "Business & Management": (
        ("transferable", "Coordination"),
        ("transferable", "Persuasion"),
        ("transferable", "Negotiation"),
        ("transferable", "Judgment and Decision Making"),
        ("transferable", "Time Management"),
        ("transferable", "Management of Financial Resources"),
        ("transferable", "Management of Material Resources"),
        ("transferable", "Management of Personnel Resources"),
        ("interest", "Enterprising"),
        ("interest", "Conventional"),
    ),
    "Social Sciences & Helping": (
        ("transferable", "Social Perceptiveness"),
        ("transferable", "Service Orientation"),
        ("transferable", "Instructing"),
        ("interest", "Social"),
    ),
    "Arts & Design": (
        ("ability", "Fluency of Ideas"),
        ("ability", "Originality"),
        ("ability", "Visual Color Discrimination"),
        ("ability", "Spatial Orientation"),
        ("ability", "Flexibility of Closure"),
        ("interest", "Artistic"),
    ),
    "Trades & Physical Work": (
        ("ability", "Static Strength"),
        ("ability", "Explosive Strength"),
        ("ability", "Dynamic Strength"),
        ("ability", "Trunk Strength"),
        ("ability", "Stamina"),
        ("ability", "Extent Flexibility"),
        ("ability", "Dynamic Flexibility"),
        ("ability", "Gross Body Coordination"),
        ("ability", "Gross Body Equilibrium"),
        ("ability", "Arm-Hand Steadiness"),
        ("ability", "Manual Dexterity"),
        ("ability", "Finger Dexterity"),
        ("ability", "Control Precision"),
        ("ability", "Multilimb Coordination"),
        ("ability", "Rate Control"),
        ("ability", "Speed of Limb Movement"),
        ("ability", "Reaction Time"),
        ("transferable", "Equipment Maintenance"),
        ("transferable", "Repairing"),
        ("transferable", "Operation and Control"),
        ("interest", "Realistic"),
    ),
}

SUBJECT_DESCRIPTIONS = {
    "Mathematics": "Derived from O*NET ratings for Mathematics and quantitative abilities.",
    "Science": "Derived from O*NET Science, reasoning abilities, and Investigative interest.",
    "Language & Communication": "Derived from O*NET reading, writing, speaking, and comprehension ratings.",
    "Technology & Computing": "Derived from O*NET technical skills and visualization ratings.",
    "Business & Management": "Derived from O*NET management, persuasion, and Enterprising/Conventional interests.",
    "Social Sciences & Helping": "Derived from O*NET social, service, and teaching skills plus Social interest.",
    "Arts & Design": "Derived from O*NET originality, visual abilities, and Artistic interest.",
    "Trades & Physical Work": "Derived from O*NET physical abilities, repair/operate skills, and Realistic interest.",
}

OTHER_TECH_AREA = "General & Other Software"

TECH_AREA_CATEGORIES: dict[str, tuple[str, ...]] = {
    "Software Development": (
        "Development environment software",
        "Object or component oriented development software",
        "Web platform development software",
        "Program testing software",
        "Compiler and decompiler software",
        "Graphical user interface development software",
        "Application server software",
        "Configuration management software",
        "Requirements analysis and system architecture software",
        "Enterprise application integration software",
        "File versioning software",
        "Portal server software",
    ),
    "Data, Databases & Analytics": (
        "Database user interface and query software",
        "Database management system software",
        "Database reporting software",
        "Data mining software",
        "Business intelligence and data analysis software",
        "Metadata management software",
        "Object oriented database management software",
        "Transaction server software",
        "Clustering software",
        "Categorization or classification software",
        "Information retrieval or search software",
        "Data conversion software",
        "Data compression software",
    ),
    "Cloud, Networking & Security": (
        "Cloud-based data access and sharing software",
        "Cloud-based management software",
        "Cloud-based protection or security software",
        "Network monitoring software",
        "Network security and virtual private network VPN equipment software",
        "Network security or virtual private network VPN management software",
        "Authentication server software",
        "Communications server software",
        "Internet directory services software",
        "Internet protocol IP multimedia subsystem software",
        "Switch or router software",
        "WAN switching software and firmware",
        "LAN software",
        "Network operating system enhancement software",
        "Network operation system software",
        "Storage networking software",
        "Platform interconnectivity software",
        "Software defined networking/ virtualization software",
        "Access software",
    ),
    "Design, CAD & Media": (
        "Computer aided design CAD software",
        "Computer aided design CAD and computer aided manufacturing CAM system",
        "Graphics or photo imaging software",
        "Desktop publishing software",
        "Web page creation and editing software",
        "Video creation and editing software",
        "Music or sound editing software",
        "Pattern design software",
        "Optical character reader OCR or scanning software",
        "Charting software",
        "Map creation software",
        "Geographic information system",
        "Action games",
        "Computer imaging software",
    ),
    "Business, Finance & Office": (
        "Office suite software",
        "Spreadsheet software",
        "Word processing software",
        "Presentation software",
        "Project management software",
        "Enterprise resource planning ERP software",
        "Financial analysis software",
        "Accounting software",
        "Human resources software",
        "Customer relationship management CRM software",
        "Document management software",
        "Time accounting software",
        "Sales and marketing software",
        "Inventory management software",
        "Materials requirements planning logistics and supply chain software",
        "Procurement software",
        "Billing and invoicing software",
        "Tax preparation software",
        "Risk management data and analysis software",
        "Compliance software",
        "Facilities management software",
        "Process mapping and design software",
        "Procedure management software",
        "Mailing and shipping software",
        "Helpdesk or call center software",
        "Contact center software",
        "Label making software",
        "Bar coding software",
        "License management software",
        "Audit software",
        "Legal management software",
        "Point of sale POS software",
    ),
    "Communication & Collaboration": (
        "Electronic mail software",
        "Video conferencing software",
        "Instant messaging software",
        "Network conferencing software",
        "Desktop communications software",
        "Mobile messaging service software",
        "Mobile operator specific application software",
        "Mobile location based services software",
        "Calendar and scheduling software",
        "Content workflow software",
        "Computer based training software",
        "Multi-media educational software",
        "Foreign language software",
        "Internet browser software",
        "Interactive voice response software",
    ),
    "Scientific, Industrial & Healthcare": (
        "Analytical or scientific software",
        "Medical software",
        "Industrial control software",
        "Expert system software",
        "Library software",
        "Aviation ground support software",
        "Flight control software",
        "Eye tracking software",
        "Voice recognition software",
        "Voice synthesizer and recognition software",
        "Text to speech conversion software",
        "Computer aided manufacturing CAM software",
    ),
    "IT Infrastructure & Operations": (
        "Operating system software",
        "Filesystem software",
        "Device drivers or system software",
        "Backup or archival software",
        "Storage media loading software",
        "Enterprise system management software",
    ),
}

TECH_AREAS = [*TECH_AREA_CATEGORIES, OTHER_TECH_AREA]

TECH_AREA_DESCRIPTIONS = {
    "Software Development": "Programming, testing, configuration, and application development tools.",
    "Data, Databases & Analytics": "Databases, data mining, reporting, business intelligence, and search tools.",
    "Cloud, Networking & Security": "Cloud platforms, networks, servers, authentication, and security tools.",
    "Design, CAD & Media": "CAD, graphics, publishing, video, audio, mapping, and imaging tools.",
    "Business, Finance & Office": "Office suites, finance, HR, CRM, supply chain, and administration tools.",
    "Communication & Collaboration": "Email, messaging, conferencing, scheduling, and learning tools.",
    "Scientific, Industrial & Healthcare": "Scientific, medical, industrial control, and specialized analysis tools.",
    "IT Infrastructure & Operations": "Operating systems, filesystems, drivers, backup, and storage tools.",
    OTHER_TECH_AREA: "Software entries that do not fall into the other grouped categories.",
}

SOFTWARE_TOOLS = [
    "Microsoft Excel",
    "Microsoft Word",
    "Microsoft Outlook",
    "Microsoft PowerPoint",
    "Microsoft Access",
    "Microsoft Project",
    "Microsoft Visio",
    "Microsoft SharePoint",
    "Microsoft Office software",
    "Google Docs",
    "Google Drive",
    "Microsoft Teams",
    "Slack",
    "Zoom",
    "Salesforce software",
    "SAP software",
    "Microsoft Dynamics",
    "Intuit QuickBooks",
    "Oracle PeopleSoft",
    "Workday software",
    "Microsoft Exchange",
    "Adobe Acrobat",
    "Adobe Photoshop",
    "Adobe Illustrator",
    "Adobe InDesign",
    "Adobe Premiere Pro",
    "Autodesk AutoCAD",
    "Dassault Systemes SolidWorks",
    "Autodesk Revit",
    "ESRI ArcGIS software",
    "Blender",
    "Python",
    "R",
    "SAS",
    "The MathWorks MATLAB",
    "IBM SPSS Statistics",
    "StataCorp Stata",
    "Tableau",
    "Microsoft Power BI",
    "Apache Hadoop",
    "Apache Spark",
    "TensorFlow",
    "PyTorch",
    "Artificial intelligence software",
    "Jupyter Notebook",
    "Structured query language SQL",
    "Microsoft SQL Server",
    "MySQL",
    "PostgreSQL",
    "MongoDB",
    "Oracle Database",
    "Hypertext markup language HTML",
    "Extensible markup language XML",
    "JavaScript",
    "TypeScript",
    "Oracle Java",
    "C",
    "C++",
    "C#",
    "React",
    "Node.js",
    "Git",
    "GitHub",
    "Atlassian JIRA",
    "Microsoft Visual Studio",
    "JetBrains IntelliJ IDEA",
    "Docker",
    "Kubernetes",
    "WordPress",
    "Amazon Web Services AWS software",
    "Microsoft Azure software",
    "Google Cloud software",
    "Linux",
    "Microsoft Windows",
    "Wireshark",
    "Virtual private networking VPN software",
    "Firewall software",
]

FEATURE_PREFIX = {
    "skills": "skill",
    "abilities": "ability",
    "interests": "interest",
    "subjects": "subject",
    "tech_areas": "tech_area",
    "software_tools": "tool",
}

PROFILE_FIELDS = tuple(FEATURE_PREFIX)
REQUIRED_FIELDS = ("interests", "skills", "abilities", "subjects", "tech_areas")
FIELD_LABELS = {
    "interests": "interest",
    "skills": "skill",
    "abilities": "ability",
    "subjects": "subject",
    "tech_areas": "technology area",
    "software_tools": "software tool",
}

ABILITY_CATEGORY_BY_PREFIX = {
    "1.A.1": "Cognitive",
    "1.A.2": "Psychomotor",
    "1.A.3": "Physical",
    "1.A.4": "Sensory",
}


def feature_key(group: str, name: str) -> str:
    return f"{FEATURE_PREFIX[group]}::{name}"


def locate_onet_dir(onet_dir: str | Path | None = None) -> Path:
    configured = onet_dir or os.getenv("ONET_DATA_DIR") or ROOT
    base = Path(configured).expanduser()
    if not base.is_dir():
        raise CareerDatasetError(f"O*NET data directory does not exist: {base}.")
    if all((base / filename).is_file() for filename in ONET_FILES.values()):
        return base
    for child in sorted(base.iterdir()):
        if child.is_dir() and all((child / filename).is_file() for filename in ONET_FILES.values()):
            return child
    missing = [filename for filename in ONET_FILES.values() if not (base / filename).is_file()]
    raise CareerDatasetError(
        f"O*NET 31.1 source files were not found in {base}. Missing: {', '.join(missing)}."
    )


def load_onet_data(onet_dir: str | Path | None = None) -> dict[str, pd.DataFrame]:
    directory = locate_onet_dir(onet_dir)
    raw: dict[str, pd.DataFrame] = {}
    for key, filename in ONET_FILES.items():
        path = directory / filename
        try:
            frame = pd.read_csv(path, dtype=str)
        except Exception as exc:
            raise CareerDatasetError(f"Could not read {filename}: {exc}") from exc
        missing_columns = REQUIRED_COLUMNS[key] - set(frame.columns)
        if missing_columns:
            raise CareerDatasetError(
                f"{filename} is missing required columns: {', '.join(sorted(missing_columns))}."
            )
        if frame.empty:
            raise CareerDatasetError(f"{filename} contains no rows.")
        raw[key] = frame
    return raw


def _clean_column(frame: pd.DataFrame, column: str) -> pd.Series:
    return frame[column].fillna("").astype(str).str.strip()


def _ordered_elements(frame: pd.DataFrame) -> list[str]:
    pairs = (
        pd.DataFrame(
            {
                "id": _clean_column(frame, "Element ID"),
                "name": _clean_column(frame, "Element Name"),
            }
        )
        .drop_duplicates()
        .sort_values(["id", "name"])
    )
    return pairs["name"].tolist()


def _importance_matrix(
    frame: pd.DataFrame, codes: list[str], elements: list[str], label: str
) -> pd.DataFrame:
    working = pd.DataFrame(
        {
            "code": _clean_column(frame, "O*NET-SOC Code"),
            "element": _clean_column(frame, "Element Name"),
            "scale": _clean_column(frame, "Scale ID").str.upper(),
            "value": pd.to_numeric(frame["Data Value"], errors="coerce"),
            "suppress": _clean_column(frame, "Recommend Suppress").str.upper(),
            "not_relevant": _clean_column(frame, "Not Relevant").str.upper(),
        }
    )
    working = working[
        (working["scale"] == "IM")
        & working["code"].isin(codes)
        & working["element"].isin(elements)
    ]
    if working.empty:
        raise CareerDatasetError(f"No Importance (IM) ratings were found in {label}.")
    flagged = (working["suppress"] == "Y") | (working["not_relevant"] == "Y")
    working.loc[flagged, "value"] = 0.0
    working = working.dropna(subset=["value"])
    duplicates = working[working.duplicated(["code", "element"], keep=False)]
    if not duplicates.empty:
        examples = duplicates[["code", "element"]].drop_duplicates().head(3).to_dict("records")
        raise CareerDatasetError(f"Duplicate ratings were found in {label}: {examples}.")
    pivot = working.pivot(index="code", columns="element", values="value").reindex(
        index=codes, columns=elements
    )
    missing = pivot.isna()
    if missing.to_numpy().any():
        missing_count = int(missing.to_numpy().sum())
        example_code = str(pivot.index[missing.any(axis=1)][0])
        raise CareerDatasetError(
            f"{label} ratings are incomplete: {missing_count} missing value(s), "
            f"for example for occupation {example_code}."
        )
    return pivot.clip(lower=0.0, upper=5.0).astype(float) / 5.0


def _interest_matrix(frame: pd.DataFrame, codes: list[str]) -> pd.DataFrame:
    working = pd.DataFrame(
        {
            "code": _clean_column(frame, "O*NET-SOC Code"),
            "element": _clean_column(frame, "Element Name"),
            "scale": _clean_column(frame, "Scale ID").str.upper(),
            "value": pd.to_numeric(frame["Data Value"], errors="coerce"),
        }
    )
    working = working[
        (working["scale"] == "OI")
        & working["code"].isin(codes)
        & working["element"].isin(RIASEC)
    ].dropna(subset=["value"])
    duplicates = working[working.duplicated(["code", "element"], keep=False)]
    if not duplicates.empty:
        raise CareerDatasetError("Duplicate Occupational Interest (OI) ratings were found.")
    pivot = working.pivot(index="code", columns="element", values="value").reindex(
        index=codes, columns=RIASEC
    )
    missing = pivot.isna()
    if missing.to_numpy().any():
        missing_count = int(missing.to_numpy().sum())
        raise CareerDatasetError(
            f"Occupational Interest (OI) ratings are incomplete: {missing_count} missing value(s)."
        )
    return pivot.clip(lower=1.0, upper=7.0).astype(float) / 7.0


def _category_area_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for area, categories in TECH_AREA_CATEGORIES.items():
        for category in categories:
            if category in lookup:
                raise CareerDatasetError(
                    f"Software category '{category}' is assigned to both {lookup[category]} and {area}."
                )
            lookup[category] = area
    return lookup


def _strip_name(frame: pd.DataFrame, column: str) -> pd.Series:
    return _clean_column(frame, column)


def preprocess_onet(raw: dict[str, pd.DataFrame]) -> dict[str, Any]:
    occupations = raw["occupations"].copy()
    occupations["code"] = _strip_name(occupations, "O*NET-SOC Code")
    occupations["title"] = _strip_name(occupations, "Title")
    occupations["description"] = _strip_name(occupations, "Description")
    occupations = occupations.drop_duplicates("code", keep="first")

    skill_source = pd.concat(
        [raw["essential_skills"], raw["transferable_skills"]], ignore_index=True
    )
    skill_elements = _ordered_elements(skill_source)
    essential_elements = set(_ordered_elements(raw["essential_skills"]))
    ability_elements = _ordered_elements(raw["abilities"])

    interest_source = raw["interests"]
    interest_codes = set(
        _clean_column(interest_source, "O*NET-SOC Code")[
            _clean_column(interest_source, "Scale ID").str.upper() == "OI"
        ]
    )
    software = raw["software"].copy()
    software["code"] = _strip_name(software, "O*NET-SOC Code")
    software["tool"] = _strip_name(software, "Workplace Example")
    software["category"] = _strip_name(software, "Element Name")
    software["hot"] = _strip_name(software, "Hot Technology").str.upper() == "Y"
    software_codes = set(software["code"])

    common_codes = (
        set(occupations["code"])
        & set(_clean_column(raw["essential_skills"], "O*NET-SOC Code"))
        & set(_clean_column(raw["transferable_skills"], "O*NET-SOC Code"))
        & set(_clean_column(raw["abilities"], "O*NET-SOC Code"))
        & interest_codes
        & software_codes
    )
    codes = sorted(common_codes)
    if not codes:
        raise CareerDatasetError(
            "No occupations have complete records across all six O*NET files."
        )

    occupation_lookup = occupations.set_index("code")
    missing_metadata = [code for code in codes if code not in occupation_lookup.index]
    if missing_metadata:
        raise CareerDatasetError(
            f"Occupation metadata is missing for {len(missing_metadata)} supported code(s)."
        )

    skill_values = _importance_matrix(skill_source, codes, skill_elements, "skills")
    ability_values = _importance_matrix(
        raw["abilities"], codes, ability_elements, "abilities"
    )
    interest_values = _interest_matrix(interest_source, codes)

    subject_values = pd.DataFrame(index=codes)
    for subject, signals in SUBJECT_SIGNALS.items():
        columns = []
        for kind, name in signals:
            if kind == "essential":
                if name not in essential_elements:
                    raise CareerDatasetError(f"Unknown essential skill signal '{name}' for {subject}.")
                columns.append(skill_values[name])
            elif kind == "transferable":
                if name not in skill_values.columns or name in essential_elements:
                    raise CareerDatasetError(f"Unknown transferable skill signal '{name}' for {subject}.")
                columns.append(skill_values[name])
            elif kind == "ability":
                if name not in ability_values.columns:
                    raise CareerDatasetError(f"Unknown ability signal '{name}' for {subject}.")
                columns.append(ability_values[name])
            elif kind == "interest":
                if name not in interest_values.columns:
                    raise CareerDatasetError(f"Unknown interest signal '{name}' for {subject}.")
                columns.append(interest_values[name])
            else:
                raise CareerDatasetError(f"Unknown signal kind '{kind}' for {subject}.")
        subject_values[subject] = pd.concat(columns, axis=1).mean(axis=1)

    software = software[software["code"].isin(codes) & (software["tool"] != "")]
    software = software.drop_duplicates(["code", "tool", "category"])
    area_lookup = _category_area_lookup()
    software["area"] = software["category"].map(lambda name: area_lookup.get(name, OTHER_TECH_AREA))
    area_counts = (
        software.groupby(["code", "area"]).size().unstack(fill_value=0).reindex(
            index=codes, columns=TECH_AREAS, fill_value=0
        )
    )
    area_totals = area_counts.sum(axis=1).replace(0, 1)
    tech_area_values = area_counts.div(area_totals, axis=0).astype(float)

    tool_rows = software[software["tool"].isin(SOFTWARE_TOOLS)]
    tool_presence = (
        tool_rows.assign(present=1.0)
        .pivot_table(index="code", columns="tool", values="present", aggfunc="max", fill_value=0.0)
        .reindex(index=codes, columns=SOFTWARE_TOOLS, fill_value=0.0)
    )

    tool_frequency = software.groupby("tool")["code"].nunique()
    category_frequency = software.groupby(["code", "category"]).size()
    tool_category_hot = (
        software.groupby(["code", "tool"])
        .agg(category=("category", "first"), hot=("hot", "max"))
        .reset_index()
    )
    related_software: dict[str, list[str]] = {}
    for code in codes:
        rows = tool_category_hot[tool_category_hot["code"] == code]
        if rows.empty:
            related_software[code] = []
            continue
        rows = rows.assign(
            category_count=rows["category"].map(lambda c: int(category_frequency.get((code, c), 0))),
            frequency=rows["tool"].map(lambda t: int(tool_frequency.get(t, 0))),
        )
        ranked = rows.sort_values(
            ["category_count", "hot", "frequency", "tool"],
            ascending=[False, False, False, True],
        )
        related_software[code] = ranked["tool"].head(6).tolist()

    feature_groups = {
        "skills": [feature_key("skills", name) for name in skill_elements],
        "abilities": [feature_key("abilities", name) for name in ability_elements],
        "interests": [feature_key("interests", name) for name in RIASEC],
        "subjects": [feature_key("subjects", name) for name in SUBJECT_SIGNALS],
        "tech_areas": [feature_key("tech_areas", name) for name in TECH_AREAS],
        "software_tools": [feature_key("software_tools", name) for name in SOFTWARE_TOOLS],
    }
    feature_names = [name for names in feature_groups.values() for name in names]
    if len(feature_names) != len(set(feature_names)):
        raise CareerDatasetError("Feature names are not unique.")
    feature_index = {name: index for index, name in enumerate(feature_names)}

    profiles = np.zeros((len(codes), len(feature_names)), dtype=np.float32)
    for name in skill_elements:
        profiles[:, feature_index[feature_key("skills", name)]] = skill_values[name].to_numpy()
    for name in ability_elements:
        profiles[:, feature_index[feature_key("abilities", name)]] = ability_values[name].to_numpy()
    for name in RIASEC:
        profiles[:, feature_index[feature_key("interests", name)]] = interest_values[name].to_numpy()
    for name in SUBJECT_SIGNALS:
        profiles[:, feature_index[feature_key("subjects", name)]] = subject_values[name].to_numpy()
    for name in TECH_AREAS:
        profiles[:, feature_index[feature_key("tech_areas", name)]] = tech_area_values[name].to_numpy()
    for name in SOFTWARE_TOOLS:
        profiles[:, feature_index[feature_key("software_tools", name)]] = tool_presence[name].to_numpy()

    skills_primary = [name for name in skill_elements if name in essential_elements]
    skills_transferable = [name for name in skill_elements if name not in essential_elements]
    skill_categories = {
        **{name: "Essential" for name in skills_primary},
        **{name: "Transferable" for name in skills_transferable},
    }
    ability_categories = {}
    ability_pairs = (
        pd.DataFrame(
            {
                "id": _clean_column(raw["abilities"], "Element ID"),
                "name": _clean_column(raw["abilities"], "Element Name"),
            }
        )
        .drop_duplicates()
        .set_index("name")["id"]
    )
    for name in ability_elements:
        prefix = ".".join(str(ability_pairs[name]).split(".")[:3])
        category = ABILITY_CATEGORY_BY_PREFIX.get(prefix)
        if category is None:
            raise CareerDatasetError(f"Unknown ability category for '{name}' ({prefix}).")
        ability_categories[name] = category

    occupations_meta = {
        code: {
            "title": str(occupation_lookup.at[code, "title"]),
            "description": str(occupation_lookup.at[code, "description"]),
            "related_software": related_software.get(code, []),
        }
        for code in codes
    }

    artifact: dict[str, Any] = {
        "occupation_ids": codes,
        "occupations": occupations_meta,
        "profiles": profiles,
        "feature_names": feature_names,
        "feature_index": feature_index,
        "feature_groups": feature_groups,
        "skill_categories": skill_categories,
        "ability_categories": ability_categories,
        "source_summary": {
            "onet_version": "31.1",
            "occupation_rows": int(len(raw["occupations"])),
            "supported_occupations": len(codes),
            "essential_skills": len(skills_primary),
            "transferable_skills": len(skills_transferable),
            "abilities": len(ability_elements),
            "interests": len(RIASEC),
            "subjects": len(SUBJECT_SIGNALS),
            "tech_areas": len(TECH_AREAS),
            "software_tools": len(SOFTWARE_TOOLS),
            "software_rows_for_supported": int(len(software)),
            "feature_count": len(feature_names),
        },
    }
    artifact["options"] = build_options(artifact)
    return artifact


def build_options(artifact: dict[str, Any]) -> dict[str, Any]:
    skill_categories = artifact["skill_categories"]
    ability_categories = artifact["ability_categories"]
    groups = artifact["feature_groups"]
    name_from_key = lambda key: key.split("::", 1)[1]
    return {
        "occupation_count": len(artifact["occupation_ids"]),
        "score_note": SCORE_NOTE,
        "interests": [
            {"name": name, "description": RIASEC_DESCRIPTIONS[name]}
            for name in RIASEC
        ],
        "skills": [
            {"name": name_from_key(key), "category": skill_categories[name_from_key(key)]}
            for key in groups["skills"]
        ],
        "abilities": [
            {"name": name_from_key(key), "category": ability_categories[name_from_key(key)]}
            for key in groups["abilities"]
        ],
        "subjects": [
            {"name": name_from_key(key), "description": SUBJECT_DESCRIPTIONS[name_from_key(key)]}
            for key in groups["subjects"]
        ],
        "tech_areas": [
            {"name": name_from_key(key), "description": TECH_AREA_DESCRIPTIONS[name_from_key(key)]}
            for key in groups["tech_areas"]
        ],
        "software_tools": [name_from_key(key) for key in groups["software_tools"]],
    }


def validate_profile_input(
    profile: dict[str, list[str]], options: dict[str, Any]
) -> dict[str, list[str]]:
    details: list[dict[str, str]] = []
    cleaned: dict[str, list[str]] = {}
    for field in PROFILE_FIELDS:
        valid = {
            name
            for name in (
                options["software_tools"]
                if field == "software_tools"
                else [item["name"] for item in options[field]]
            )
        }
        label = FIELD_LABELS[field]
        values = profile.get(field) or []
        selected: list[str] = []
        for value in values:
            if not isinstance(value, str) or value not in valid:
                details.append(
                    {
                        "field": field,
                        "message": f"Unknown {label} option: '{value}'.",
                        "type": "unknown_value",
                    }
                )
                continue
            if value not in selected:
                selected.append(value)
        if field in REQUIRED_FIELDS and not selected:
            details.append(
                {
                    "field": field,
                    "message": f"Select at least one {label}.",
                    "type": "missing",
                }
            )
        cleaned[field] = selected
    if details:
        raise CareerValidationError("Invalid career profile.", details)
    return cleaned


def vectorize_profile(
    profile: dict[str, list[str]], feature_index: dict[str, int], size: int
) -> np.ndarray:
    vector = np.zeros(size, dtype=np.float32)
    for field, prefix in FEATURE_PREFIX.items():
        for name in profile.get(field, []):
            index = feature_index.get(f"{prefix}::{name}")
            if index is not None:
                vector[index] = 1.0
    return vector


def _sample_group(
    rng: np.random.Generator,
    row: np.ndarray,
    indices: np.ndarray,
    count: int,
    vector: np.ndarray,
    *,
    power: float = 2.5,
    base_weight: float = 0.02,
) -> None:
    count = min(count, len(indices))
    weights = (row[indices].astype(np.float64) + base_weight) ** power
    total = weights.sum()
    if total <= 0:
        weights = np.ones(len(indices), dtype=np.float64)
        total = weights.sum()
    chosen = rng.choice(indices, size=count, replace=False, p=weights / total)
    vector[chosen] = 1.0


def generate_synthetic_profiles(
    artifact: dict[str, Any],
    samples_per_occupation: int = 64,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    profiles = artifact["profiles"]
    occupation_ids = artifact["occupation_ids"]
    feature_index = artifact["feature_index"]
    group_indices = {
        group: np.array([feature_index[name] for name in names], dtype=np.int64)
        for group, names in artifact["feature_groups"].items()
    }
    rng = np.random.default_rng(seed)
    total_rows = len(occupation_ids) * samples_per_occupation
    features = np.zeros((total_rows, profiles.shape[1]), dtype=np.float32)
    labels = np.empty(total_rows, dtype=object)
    row_number = 0
    tool_indices = group_indices["software_tools"]
    for occupation_index, code in enumerate(occupation_ids):
        base = profiles[occupation_index]
        for _ in range(samples_per_occupation):
            vector = features[row_number]
            _sample_group(rng, base, group_indices["skills"], int(rng.integers(5, 10)), vector)
            _sample_group(rng, base, group_indices["abilities"], int(rng.integers(5, 10)), vector)
            _sample_group(rng, base, group_indices["interests"], int(rng.integers(2, 4)), vector)
            _sample_group(rng, base, group_indices["subjects"], int(rng.integers(2, 5)), vector)
            _sample_group(
                rng,
                base,
                group_indices["tech_areas"],
                int(rng.integers(1, 4)),
                vector,
                power=1.0,
                base_weight=0.005,
            )
            if rng.random() >= 0.2:
                tool_count = int(rng.integers(2, 8))
                present = tool_indices[base[tool_indices] > 0]
                if len(present) == 0:
                    chosen = rng.choice(tool_indices, size=tool_count, replace=False).tolist()
                else:
                    aligned = min(len(present), max(1, int(round(tool_count * 0.9))))
                    chosen = rng.choice(present, size=aligned, replace=False).tolist()
                    remaining = np.setdiff1d(tool_indices, chosen)
                    if len(chosen) < tool_count:
                        extra = rng.choice(remaining, size=tool_count - len(chosen), replace=False)
                        chosen.extend(extra.tolist())
                vector[chosen] = 1.0
            labels[row_number] = code
            row_number += 1
    return features, labels


def _join_clauses(clauses: list[str]) -> str:
    if len(clauses) == 1:
        return clauses[0]
    return f"{', '.join(clauses[:-1])}, and {clauses[-1]}"


def _build_recommendation(
    bundle: dict[str, Any], class_index: int, score: float, profile: dict[str, list[str]]
) -> dict[str, Any]:
    code = bundle["occupation_ids"][class_index]
    metadata = bundle["occupations"][code]
    row = bundle["profiles"][class_index]
    feature_index = bundle["feature_index"]
    groups = bundle["feature_groups"]
    selected = {field: set(profile[field]) for field in PROFILE_FIELDS}

    def value(group: str, key: str) -> float:
        name = key.split("::", 1)[1]
        return float(row[feature_index[feature_key(group, name)]])

    skill_rows = [(key.split("::", 1)[1], value("skills", key)) for key in groups["skills"]]
    ability_rows = [(key.split("::", 1)[1], value("abilities", key)) for key in groups["abilities"]]
    interest_rows = [(key.split("::", 1)[1], value("interests", key)) for key in groups["interests"]]
    subject_rows = [(key.split("::", 1)[1], value("subjects", key)) for key in groups["subjects"]]

    matching_skills = sorted(
        [
            (name, score_value)
            for name, score_value in skill_rows
            if name in selected["skills"] and score_value >= SKILL_MATCH_THRESHOLD
        ],
        key=lambda item: (-item[1], item[0]),
    )
    skills_to_improve = sorted(
        [
            (name, score_value)
            for name, score_value in skill_rows
            if name not in selected["skills"] and score_value >= SKILL_MATCH_THRESHOLD
        ],
        key=lambda item: (-item[1], item[0]),
    )[:5]
    relevant_abilities = sorted(ability_rows, key=lambda item: (-item[1], item[0]))[:5]
    matching_abilities = sorted(
        [
            (name, score_value)
            for name, score_value in ability_rows
            if name in selected["abilities"] and score_value >= ABILITY_MATCH_THRESHOLD
        ],
        key=lambda item: (-item[1], item[0]),
    )
    matching_interests = sorted(
        [
            name
            for name, score_value in interest_rows
            if name in selected["interests"] and score_value >= INTEREST_MATCH_THRESHOLD
        ]
    )
    matching_subjects = sorted(
        [
            name
            for name, score_value in subject_rows
            if name in selected["subjects"] and score_value >= SUBJECT_MATCH_THRESHOLD
        ]
    )

    clauses: list[str] = []
    if matching_skills:
        clauses.append(
            "matches your selected skills (" + ", ".join(name for name, _ in matching_skills[:3]) + ")"
        )
    if matching_interests:
        clauses.append("aligns with your interest in " + ", ".join(matching_interests[:3]))
    if matching_subjects:
        clauses.append("overlaps with your subject choices (" + ", ".join(matching_subjects[:2]) + ")")
    if matching_abilities:
        clauses.append(
            "uses abilities you selected (" + ", ".join(name for name, _ in matching_abilities[:2]) + ")"
        )
    if clauses:
        explanation = f"This occupation {_join_clauses(clauses)}."
    else:
        explanation = (
            "The model ranked this occupation highest for your profile, with no strong "
            "direct overlap in the selected skills, abilities, subjects, or interests."
        )
    if skills_to_improve:
        explanation += " Skills to build: " + ", ".join(name for name, _ in skills_to_improve[:3]) + "."

    return {
        "occupation_code": code,
        "title": metadata["title"],
        "score": round(float(score), 4),
        "description": metadata["description"],
        "explanation": explanation,
        "matching_skills": [name for name, _ in matching_skills[:6]],
        "skills_to_improve": [name for name, _ in skills_to_improve],
        "relevant_abilities": [name for name, _ in relevant_abilities],
        "matching_abilities": [name for name, _ in matching_abilities[:6]],
        "matching_interests": matching_interests,
        "matching_subjects": matching_subjects,
        "related_software": list(metadata.get("related_software", [])),
    }


class CareerState:
    def __init__(self, model_path: Path | None = None) -> None:
        self.model_path = Path(model_path) if model_path else CAREER_MODEL_PATH
        self.bundle: dict[str, Any] | None = None
        self.load_error: str | None = None

    @property
    def loaded(self) -> bool:
        return self.bundle is not None

    def load(self) -> None:
        try:
            bundle = joblib.load(self.model_path)
            required = {
                "model",
                "feature_names",
                "feature_groups",
                "feature_index",
                "profiles",
                "occupation_ids",
                "occupations",
                "options",
                "score_note",
            }
            if not isinstance(bundle, dict) or not required <= set(bundle):
                raise ValueError("career model file is missing required keys")
            occupation_ids = [str(code) for code in bundle["occupation_ids"]]
            classes = [str(label) for label in bundle["model"].classes_]
            if classes != occupation_ids:
                raise ValueError("career model classes do not match stored occupations")
            profiles = np.asarray(bundle["profiles"])
            if profiles.shape != (len(occupation_ids), len(bundle["feature_names"])):
                raise ValueError("career occupation profiles have an unexpected shape")
            self.bundle = bundle
            self.load_error = None
            logger.info(
                "Loaded career recommender with %d occupations and %d features from %s",
                len(occupation_ids),
                len(bundle["feature_names"]),
                self.model_path,
            )
        except Exception as exc:
            self.bundle = None
            self.load_error = str(exc)
            logger.exception("Failed to load career model from %s", self.model_path)

    def options(self) -> dict[str, Any]:
        if self.bundle is None:
            raise CareerModelNotLoadedError(CAREER_MODEL_NOT_LOADED_MESSAGE)
        return self.bundle["options"]

    def recommend(self, profile: dict[str, list[str]]) -> dict[str, Any]:
        if self.bundle is None:
            raise CareerModelNotLoadedError(CAREER_MODEL_NOT_LOADED_MESSAGE)
        cleaned = validate_profile_input(profile, self.bundle["options"])
        vector = vectorize_profile(
            cleaned, self.bundle["feature_index"], len(self.bundle["feature_names"])
        )
        try:
            probabilities = self.bundle["model"].predict_proba(vector.reshape(1, -1))[0]
        except Exception as exc:
            raise CareerPredictionError(str(exc)) from exc
        order = np.argsort(-probabilities, kind="stable")[:TOP_K]
        recommendations = [
            _build_recommendation(self.bundle, int(index), float(probabilities[index]), cleaned)
            for index in order
        ]
        return {
            "occupation_count": len(self.bundle["occupation_ids"]),
            "recommendations": recommendations,
            "score_note": self.bundle["score_note"],
        }
