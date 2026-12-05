"""Skill taxonomy and curated learning resources.

A single canonical vocabulary keeps resume extraction, job requirements and
gap analysis talking about the same skill ("React.js" -> "React").
"""

from __future__ import annotations

import re

# canonical -> {category, aliases}
SKILL_VOCABULARY: dict[str, dict] = {
    # Languages
    "Python": {"category": "language", "aliases": ["python", "python3"]},
    "Java": {"category": "language", "aliases": ["java"]},
    "JavaScript": {"category": "language", "aliases": ["javascript", "js", "es6"]},
    "TypeScript": {"category": "language", "aliases": ["typescript"]},
    "C++": {"category": "language", "aliases": ["c++", "cpp"]},
    "C#": {"category": "language", "aliases": ["c#", "c sharp"]},
    "SQL": {"category": "language", "aliases": ["sql"]},
    "HTML": {"category": "language", "aliases": ["html", "html5"]},
    "CSS": {"category": "language", "aliases": ["css", "css3"]},
    "Go": {"category": "language", "aliases": ["golang"]},
    "PHP": {"category": "language", "aliases": ["php"]},
    "Kotlin": {"category": "language", "aliases": ["kotlin"]},
    "Swift": {"category": "language", "aliases": ["swift"]},
    "R": {"category": "language", "aliases": ["r programming"]},
    # Frontend
    "React": {"category": "frontend", "aliases": ["react", "react.js", "reactjs"]},
    "Next.js": {"category": "frontend", "aliases": ["next.js", "nextjs"]},
    "Vue": {"category": "frontend", "aliases": ["vue", "vue.js", "vuejs"]},
    "Angular": {"category": "frontend", "aliases": ["angular"]},
    "Tailwind CSS": {"category": "frontend", "aliases": ["tailwind", "tailwindcss", "tailwind css"]},
    "Redux": {"category": "frontend", "aliases": ["redux"]},
    "React Native": {"category": "mobile", "aliases": ["react native"]},
    "Flutter": {"category": "mobile", "aliases": ["flutter"]},
    # Backend
    "Flask": {"category": "backend", "aliases": ["flask"]},
    "Django": {"category": "backend", "aliases": ["django"]},
    "FastAPI": {"category": "backend", "aliases": ["fastapi"]},
    "Node.js": {"category": "backend", "aliases": ["node.js", "nodejs", "node js"]},
    "Express": {"category": "backend", "aliases": ["express.js", "expressjs"]},
    "Spring Boot": {"category": "backend", "aliases": ["spring boot", "springboot"]},
    "REST APIs": {"category": "backend", "aliases": ["rest api", "rest apis", "restful api", "restful apis"]},
    "GraphQL": {"category": "backend", "aliases": ["graphql"]},
    "Microservices": {"category": "backend", "aliases": ["microservices", "microservice"]},
    # Data stores
    "PostgreSQL": {"category": "database", "aliases": ["postgresql", "postgres"]},
    "MySQL": {"category": "database", "aliases": ["mysql"]},
    "MongoDB": {"category": "database", "aliases": ["mongodb", "mongo"]},
    "Redis": {"category": "database", "aliases": ["redis"]},
    "SQLite": {"category": "database", "aliases": ["sqlite"]},
    # Data / AI
    "Machine Learning": {"category": "ai", "aliases": ["machine learning", "ml models"]},
    "Deep Learning": {"category": "ai", "aliases": ["deep learning", "neural networks"]},
    "NLP": {"category": "ai", "aliases": ["nlp", "natural language processing"]},
    "Computer Vision": {"category": "ai", "aliases": ["computer vision", "opencv"]},
    "TensorFlow": {"category": "ai", "aliases": ["tensorflow"]},
    "PyTorch": {"category": "ai", "aliases": ["pytorch", "torch"]},
    "scikit-learn": {"category": "ai", "aliases": ["scikit-learn", "sklearn", "scikit learn"]},
    "Pandas": {"category": "data", "aliases": ["pandas"]},
    "NumPy": {"category": "data", "aliases": ["numpy"]},
    "Data Analysis": {"category": "data", "aliases": ["data analysis", "data analytics"]},
    "Power BI": {"category": "data", "aliases": ["power bi", "powerbi"]},
    "Tableau": {"category": "data", "aliases": ["tableau"]},
    "Excel": {"category": "data", "aliases": ["excel", "spreadsheets"]},
    "Apache Spark": {"category": "data", "aliases": ["apache spark", "pyspark"]},
    "Kafka": {"category": "data", "aliases": ["kafka"]},
    "Airflow": {"category": "data", "aliases": ["airflow"]},
    # Cloud / DevOps
    "Docker": {"category": "devops", "aliases": ["docker"]},
    "Kubernetes": {"category": "devops", "aliases": ["kubernetes", "k8s"]},
    "AWS": {"category": "cloud", "aliases": ["aws", "amazon web services"]},
    "GCP": {"category": "cloud", "aliases": ["gcp", "google cloud"]},
    "Azure": {"category": "cloud", "aliases": ["azure"]},
    "CI/CD": {"category": "devops", "aliases": ["ci/cd", "continuous integration", "github actions"]},
    "Terraform": {"category": "devops", "aliases": ["terraform"]},
    "Linux": {"category": "devops", "aliases": ["linux", "unix", "bash"]},
    "Git": {"category": "tooling", "aliases": ["git", "github", "gitlab", "version control"]},
    "Postman": {"category": "tooling", "aliases": ["postman"]},
    # CS fundamentals
    "Data Structures": {"category": "fundamentals", "aliases": ["data structures", "dsa", "algorithms"]},
    "System Design": {"category": "fundamentals", "aliases": ["system design", "distributed systems"]},
    "OOP": {"category": "fundamentals", "aliases": ["oop", "object oriented", "object-oriented"]},
    "Operating Systems": {"category": "fundamentals", "aliases": ["operating systems"]},
    "Computer Networks": {"category": "fundamentals", "aliases": ["computer networks", "networking"]},
    # Testing / tools
    "pytest": {"category": "testing", "aliases": ["pytest"]},
    "Jest": {"category": "testing", "aliases": ["jest"]},
    "Unit Testing": {"category": "testing", "aliases": ["unit testing", "unit tests"]},
    "Agile": {"category": "process", "aliases": ["agile", "scrum"]},
    "Figma": {"category": "design", "aliases": ["figma"]},
    "UI/UX": {"category": "design", "aliases": ["ui/ux", "user experience"]},
    # Soft skills
    "Communication": {"category": "soft", "aliases": ["communication"]},
    "Teamwork": {"category": "soft", "aliases": ["teamwork", "team player", "collaboration"]},
    "Leadership": {"category": "soft", "aliases": ["leadership", "team lead"]},
    "Problem Solving": {"category": "soft", "aliases": ["problem solving", "problem-solving"]},
    "Time Management": {"category": "soft", "aliases": ["time management"]},
    "Adaptability": {"category": "soft", "aliases": ["adaptability", "quick learner"]},
    "Critical Thinking": {"category": "soft", "aliases": ["critical thinking", "analytical skills"]},
}

SOFT_SKILLS = {name for name, meta in SKILL_VOCABULARY.items() if meta["category"] == "soft"}

_ALIAS_PATTERNS: list[tuple[re.Pattern, str]] = []
for _canonical, _meta in SKILL_VOCABULARY.items():
    for _alias in _meta["aliases"]:
        _pattern = r"(?<![A-Za-z0-9+#])" + re.escape(_alias) + r"(?![A-Za-z0-9+#])"
        _ALIAS_PATTERNS.append((re.compile(_pattern, re.IGNORECASE), _canonical))


def canonical_skill(name: str) -> str:
    lowered = (name or "").strip().lower()
    for canonical, meta in SKILL_VOCABULARY.items():
        if lowered == canonical.lower() or lowered in [a.lower() for a in meta["aliases"]]:
            return canonical
    return (name or "").strip()


def skill_category(name: str) -> str:
    canonical = canonical_skill(name)
    return SKILL_VOCABULARY.get(canonical, {}).get("category", "other")


def extract_skills(text: str) -> list[str]:
    """Return canonical skills ordered by where they first appear in the text."""
    if not text:
        return []
    found: dict[str, int] = {}
    for pattern, canonical in _ALIAS_PATTERNS:
        match = pattern.search(text)
        if match and (canonical not in found or match.start() < found[canonical]):
            found[canonical] = match.start()
    return [name for name, _pos in sorted(found.items(), key=lambda item: item[1])]


# Role -> required skills. Used for gap analysis and as a fallback when a job
# description lists no recognisable technologies.
ROLE_SKILLS: dict[str, list[str]] = {
    "python developer": ["Python", "OOP", "SQL", "REST APIs", "Flask", "Git", "Data Structures", "Docker"],
    "backend developer": ["Python", "REST APIs", "SQL", "PostgreSQL", "Flask", "Docker", "Git", "System Design"],
    "frontend developer": ["JavaScript", "React", "HTML", "CSS", "Tailwind CSS", "REST APIs", "Git"],
    "full stack developer": ["JavaScript", "React", "Python", "REST APIs", "SQL", "Git", "Docker"],
    "ai/ml engineer": ["Python", "Machine Learning", "Deep Learning", "scikit-learn", "Pandas", "NumPy", "TensorFlow", "SQL"],
    "machine learning engineer": ["Python", "Machine Learning", "Deep Learning", "PyTorch", "scikit-learn", "Pandas", "Docker"],
    "data analyst": ["SQL", "Excel", "Python", "Pandas", "Data Analysis", "Power BI", "Tableau"],
    "data scientist": ["Python", "Machine Learning", "Pandas", "NumPy", "SQL", "Data Analysis", "scikit-learn"],
    "java developer": ["Java", "OOP", "Spring Boot", "SQL", "REST APIs", "Git", "Data Structures"],
    "react developer": ["JavaScript", "React", "Redux", "HTML", "CSS", "REST APIs", "Git"],
    "devops engineer": ["Linux", "Docker", "Kubernetes", "AWS", "CI/CD", "Terraform", "Git"],
    "software engineer": ["Data Structures", "OOP", "Git", "SQL", "REST APIs", "System Design"],
    "qa engineer": ["Unit Testing", "pytest", "Jest", "SQL", "Git", "Problem Solving"],
    "business analyst": ["SQL", "Excel", "Data Analysis", "Communication", "Agile"],
    "android developer": ["Kotlin", "Java", "OOP", "REST APIs", "Git", "Unit Testing"],
    "hr": ["Communication", "Teamwork", "Time Management", "Problem Solving"],
}

_ROLE_ALIASES = {
    "python developer": ["python developer", "python engineer", "python internship", "python intern", "django developer", "flask developer"],
    "backend developer": ["backend developer", "back-end developer", "backend engineer", "server side developer"],
    "frontend developer": ["frontend developer", "front-end developer", "frontend engineer", "ui developer"],
    "full stack developer": ["full stack", "fullstack", "full-stack"],
    "ai/ml engineer": ["ai/ml", "ai engineer", "machine learning", "ml engineer", "artificial intelligence", "deep learning engineer"],
    "machine learning engineer": ["machine learning engineer", "mlops"],
    "data analyst": ["data analyst", "business intelligence analyst", "mis analyst"],
    "data scientist": ["data scientist", "data science"],
    "java developer": ["java developer", "java engineer", "java backend"],
    "react developer": ["react developer", "react.js developer", "react engineer"],
    "devops engineer": ["devops", "site reliability", "sre", "platform engineer"],
    "software engineer": ["software engineer", "sde", "software developer", "swe"],
    "qa engineer": ["qa engineer", "quality assurance", "test engineer", "sdet"],
    "business analyst": ["business analyst", "product analyst"],
    "android developer": ["android developer", "android engineer"],
}


def infer_role(title_or_text: str) -> str:
    """Map free text to a canonical role key (best effort, deterministic)."""
    lowered = (title_or_text or "").lower()
    best: tuple[int, str] | None = None
    for role, aliases in _ROLE_ALIASES.items():
        for alias in aliases:
            if alias in lowered and (best is None or len(alias) > best[0]):
                best = (len(alias), role)
    if best:
        return best[1]
    for role in ROLE_SKILLS:
        if role in lowered:
            return role
    return "software engineer"


def required_skills_for_role(role: str) -> list[str]:
    return ROLE_SKILLS.get(infer_role(role), ROLE_SKILLS["software engineer"])


# Curated, real documentation/course links for roadmap tasks.
LEARNING_RESOURCES: dict[str, dict[str, str]] = {
    "Python": {"title": "Official Python Tutorial", "url": "https://docs.python.org/3/tutorial/"},
    "Java": {"title": "Dev.java Tutorials", "url": "https://dev.java/learn/"},
    "JavaScript": {"title": "MDN JavaScript Guide", "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"},
    "TypeScript": {"title": "TypeScript Handbook", "url": "https://www.typescriptlang.org/docs/handbook/intro.html"},
    "React": {"title": "React Learn", "url": "https://react.dev/learn"},
    "Next.js": {"title": "Next.js Learn", "url": "https://nextjs.org/learn"},
    "Flask": {"title": "Flask Quickstart", "url": "https://flask.palletsprojects.com/en/stable/quickstart/"},
    "Django": {"title": "Django Tutorial", "url": "https://docs.djangoproject.com/en/stable/intro/tutorial01/"},
    "FastAPI": {"title": "FastAPI Tutorial", "url": "https://fastapi.tiangolo.com/tutorial/"},
    "Node.js": {"title": "Node.js Learn", "url": "https://nodejs.org/en/learn"},
    "Spring Boot": {"title": "Spring Boot Guides", "url": "https://spring.io/guides"},
    "REST APIs": {"title": "MDN HTTP Overview", "url": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview"},
    "SQL": {"title": "SQLBolt Interactive Lessons", "url": "https://sqlbolt.com/"},
    "PostgreSQL": {"title": "PostgreSQL Tutorial", "url": "https://www.postgresql.org/docs/current/tutorial.html"},
    "MongoDB": {"title": "MongoDB University", "url": "https://learn.mongodb.com/"},
    "Docker": {"title": "Docker Get Started", "url": "https://docs.docker.com/get-started/"},
    "Kubernetes": {"title": "Kubernetes Basics", "url": "https://kubernetes.io/docs/tutorials/kubernetes-basics/"},
    "AWS": {"title": "AWS Skill Builder", "url": "https://skillbuilder.aws/"},
    "GCP": {"title": "Google Cloud Training", "url": "https://cloud.google.com/learn/training"},
    "CI/CD": {"title": "GitHub Actions Quickstart", "url": "https://docs.github.com/en/actions/quickstart"},
    "Git": {"title": "Pro Git Book", "url": "https://git-scm.com/book/en/v2"},
    "Machine Learning": {"title": "Google Machine Learning Crash Course", "url": "https://developers.google.com/machine-learning/crash-course"},
    "Deep Learning": {"title": "Deep Learning Specialization", "url": "https://www.coursera.org/specializations/deep-learning"},
    "NLP": {"title": "Hugging Face NLP Course", "url": "https://huggingface.co/learn/nlp-course"},
    "TensorFlow": {"title": "TensorFlow Tutorials", "url": "https://www.tensorflow.org/tutorials"},
    "PyTorch": {"title": "PyTorch Tutorials", "url": "https://pytorch.org/tutorials/"},
    "scikit-learn": {"title": "scikit-learn User Guide", "url": "https://scikit-learn.org/stable/user_guide.html"},
    "Pandas": {"title": "Pandas 10 Minutes to pandas", "url": "https://pandas.pydata.org/docs/user_guide/10min.html"},
    "NumPy": {"title": "NumPy Absolute Beginners", "url": "https://numpy.org/doc/stable/user/absolute_beginners.html"},
    "Data Analysis": {"title": "Kaggle Data Analysis Course", "url": "https://www.kaggle.com/learn/data-analysis"},
    "Power BI": {"title": "Microsoft Power BI Learning", "url": "https://learn.microsoft.com/en-us/power-bi/"},
    "Tableau": {"title": "Tableau Free Training Videos", "url": "https://www.tableau.com/learn/training/20201"},
    "Data Structures": {"title": "NeetCode Roadmap", "url": "https://neetcode.io/roadmap"},
    "System Design": {"title": "System Design Primer", "url": "https://github.com/donnemartin/system-design-primer"},
    "OOP": {"title": "MDN OOP Concepts", "url": "https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Advanced_JavaScript_objects/Object-oriented_programming"},
    "Docker Compose": {"title": "Docker Compose Docs", "url": "https://docs.docker.com/compose/"},
    "Unit Testing": {"title": "pytest Documentation", "url": "https://docs.pytest.org/en/stable/"},
    "pytest": {"title": "pytest Documentation", "url": "https://docs.pytest.org/en/stable/"},
    "Jest": {"title": "Jest Getting Started", "url": "https://jestjs.io/docs/getting-started"},
    "Tailwind CSS": {"title": "Tailwind CSS Docs", "url": "https://tailwindcss.com/docs/installation"},
    "Redux": {"title": "Redux Essentials", "url": "https://redux.js.org/tutorials/essentials/part-1-overview-concepts"},
    "GraphQL": {"title": "GraphQL Learn", "url": "https://graphql.org/learn/"},
    "Kotlin": {"title": "Kotlin Docs", "url": "https://kotlinlang.org/docs/getting-started.html"},
    "Communication": {"title": "MindTools Communication Skills", "url": "https://www.mindtools.com/"},
    "Problem Solving": {"title": "FreeCodeCamp Problem Solving", "url": "https://www.freecodecamp.org/learn/"},
}

DEFAULT_RESOURCE = {"title": "roadmap.sh learning paths", "url": "https://roadmap.sh/"}


def resource_for(skill: str) -> dict[str, str]:
    return LEARNING_RESOURCES.get(canonical_skill(skill), DEFAULT_RESOURCE)
