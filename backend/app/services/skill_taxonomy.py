"""Maintainable skill & technical tool taxonomy for resume normalization."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class CanonicalSkill:
    """Normalized skill entry with canonical display name and category."""

    canonical_name: str
    category: str  # language | framework | database | cloud | technical_tool | ml_ai | skill


# Maps canonical skill -> (category, aliases)
_TAXONOMY_DEFINITIONS: dict[str, tuple[str, tuple[str, ...]]] = {
    # Programming Languages
    "Python": ("language", ("python", "python3", "py")),
    "TypeScript": ("language", ("typescript", "ts")),
    "JavaScript": ("language", ("javascript", "js", "ecmascript", "es6")),
    "Java": ("language", ("java", "jdk")),
    "C++": ("language", ("c++", "cpp")),
    "C#": ("language", ("c#", "csharp", "c-sharp")),
    "C": ("language", ("c language",)),
    "Go": ("language", ("go", "golang")),
    "Rust": ("language", ("rust", "rustlang")),
    "SQL": ("language", ("sql", "t-sql", "pl/sql")),
    "HTML": ("language", ("html", "html5")),
    "CSS": ("language", ("css", "css3")),
    "Bash": ("language", ("bash", "shell", "shell scripting", "zsh")),
    # Frameworks & Libraries
    "FastAPI": ("framework", ("fastapi", "fast api")),
    "Django": ("framework", ("django", "drf", "django rest framework")),
    "Flask": ("framework", ("flask",)),
    "SQLAlchemy": ("framework", ("sqlalchemy", "sqlalchemy 2", "sqlalchemy 2.x")),
    "React": ("framework", ("react", "reactjs", "react.js")),
    "Next.js": ("framework", ("next.js", "nextjs", "next")),
    "Node.js": ("framework", ("node.js", "nodejs", "node")),
    "Express": ("framework", ("express", "expressjs", "express.js")),
    "Tailwind CSS": ("framework", ("tailwind", "tailwindcss", "tailwind css")),
    "Spring Boot": ("framework", ("spring boot", "springboot")),
    "GraphQL": ("framework", ("graphql",)),
    "REST API": ("skill", ("rest", "rest api", "restful apis", "restful api")),
    # Databases
    "PostgreSQL": ("database", ("postgresql", "postgres", "psql", "pg")),
    "Neon PostgreSQL": ("database", ("neon", "neon postgres", "neon postgresql")),
    "MySQL": ("database", ("mysql",)),
    "MongoDB": ("database", ("mongodb", "mongo")),
    "Redis": ("database", ("redis",)),
    "SQLite": ("database", ("sqlite", "sqlite3")),
    "Elasticsearch": ("database", ("elasticsearch", "elastic search")),
    # Cloud & Infrastructure
    "AWS": ("cloud", ("aws", "amazon web services")),
    "Google Cloud": ("cloud", ("gcp", "google cloud", "google cloud platform")),
    "Azure": ("cloud", ("azure", "microsoft azure")),
    "Cloudflare R2": ("cloud", ("cloudflare r2", "r2")),
    "Cloudflare": ("cloud", ("cloudflare", "cloudflare workers")),
    "Vercel": ("cloud", ("vercel",)),
    # Technical Tools & DevOps
    "Docker": ("technical_tool", ("docker", "docker compose", "docker-compose")),
    "Kubernetes": ("technical_tool", ("kubernetes", "k8s")),
    "Git": ("technical_tool", ("git",)),
    "GitHub": ("technical_tool", ("github", "github actions")),
    "Linux": ("technical_tool", ("linux", "ubuntu")),
    "Terraform": ("technical_tool", ("terraform",)),
    "Celery": ("technical_tool", ("celery",)),
    "Alembic": ("technical_tool", ("alembic",)),
    "Playwright": ("technical_tool", ("playwright",)),
    "pytest": ("technical_tool", ("pytest",)),
    "Postman": ("technical_tool", ("postman",)),
    "Jira": ("technical_tool", ("jira",)),
    "Figma": ("technical_tool", ("figma",)),
    # ML / Data / NLP
    "spaCy": ("ml_ai", ("spacy",)),
    "PyTorch": ("ml_ai", ("pytorch", "torch")),
    "TensorFlow": ("ml_ai", ("tensorflow", "tf")),
    "scikit-learn": ("ml_ai", ("scikit-learn", "sklearn")),
    "Pandas": ("ml_ai", ("pandas",)),
    "NumPy": ("ml_ai", ("numpy",)),
    "LangChain": ("ml_ai", ("langchain",)),
    # General Engineering Skills
    "System Design": ("skill", ("system design", "distributed systems")),
    "Microservices": ("skill", ("microservices", "microservice architecture")),
    "CI/CD": ("skill", ("ci/cd", "cicd", "continuous integration")),
    "Unit Testing": ("skill", ("unit testing", "tdd", "test driven development")),
}


def _build_alias_index() -> dict[str, CanonicalSkill]:
    index: dict[str, CanonicalSkill] = {}
    for canonical, (category, aliases) in _TAXONOMY_DEFINITIONS.items():
        entry = CanonicalSkill(canonical_name=canonical, category=category)
        index[canonical.lower()] = entry
        for alias in aliases:
            index[alias.lower()] = entry
    return index


SKILL_ALIAS_INDEX: dict[str, CanonicalSkill] = _build_alias_index()


def all_taxonomy_aliases() -> list[tuple[str, CanonicalSkill]]:
    """Return all known aliases sorted longest-first for phrase matching."""
    return sorted(SKILL_ALIAS_INDEX.items(), key=lambda pair: len(pair[0]), reverse=True)


def normalize_skill(raw_skill: str) -> CanonicalSkill:
    """Normalize a raw skill/tool string against the ApplyPilot skill taxonomy."""
    cleaned = re.sub(r"\s+", " ", raw_skill.strip())
    key = cleaned.lower()
    if key in SKILL_ALIAS_INDEX:
        return SKILL_ALIAS_INDEX[key]
    return CanonicalSkill(canonical_name=cleaned, category="skill")


def normalize_skill_list(raw_skills: list[str]) -> list[CanonicalSkill]:
    """Normalize and deduplicate a list of skills preserving first-seen order."""
    seen: set[str] = set()
    results: list[CanonicalSkill] = []
    for raw in raw_skills:
        if not raw or not raw.strip():
            continue
        norm = normalize_skill(raw)
        dedup_key = norm.canonical_name.lower()
        if dedup_key not in seen:
            seen.add(dedup_key)
            results.append(norm)
    return results
