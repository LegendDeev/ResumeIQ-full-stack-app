"""Controlled skill taxonomy (ESCO / O*NET style), aliases, target roles, and learning resources."""

SEED_SKILLS = [
    # Programming
    ("Python", "Programming", "py,python3"),
    ("JavaScript", "Programming", "js,ecmascript,es6"),
    ("TypeScript", "Programming", "ts"),
    ("Java", "Programming", "jdk,j2ee,core java"),
    ("C++", "Programming", "cpp,cplusplus"),
    ("C", "Programming", "ansi c"),
    ("Go", "Programming", "golang"),
    ("Rust", "Programming", "rustlang"),
    ("R", "Programming", "rlang,r studio"),
    ("Scala", "Programming", "scala"),
    ("Bash", "Programming", "shell scripting,shell,zsh"),

    # Data / ML
    ("Machine Learning", "Data / ML", "ml,statistical learning"),
    ("Deep Learning", "Data / ML", "dl,neural networks"),
    ("Natural Language Processing", "Data / ML", "nlp,text mining"),
    ("Computer Vision", "Data / ML", "cv,image processing"),
    ("TensorFlow", "Data / ML", "tf,tf2"),
    ("PyTorch", "Data / ML", "torch"),
    ("scikit-learn", "Data / ML", "sklearn,scikit learn"),
    ("Pandas", "Data / ML", "pd"),
    ("NumPy", "Data / ML", "np"),
    ("Statistics", "Data / ML", "statistical analysis,probability,hypothesis testing"),
    ("Data Analysis", "Data / ML", "eda,exploratory data analysis"),
    ("Power BI", "Data / ML", "powerbi"),
    ("Tableau", "Data / ML", "tableau desktop"),
    ("Excel", "Data / ML", "ms excel,microsoft excel,spreadsheets"),
    ("spaCy", "Data / ML", "spacy"),
    ("Hugging Face", "Data / ML", "transformers,huggingface"),
    ("LangChain", "Data / ML", "langchain"),

    # Web & Frameworks
    ("React", "Web", "reactjs,react.js"),
    ("Next.js", "Web", "nextjs"),
    ("Angular", "Web", "angularjs"),
    ("Vue.js", "Web", "vue,vuejs"),
    ("Node.js", "Web", "nodejs,node"),
    ("Express.js", "Web", "express,expressjs"),
    ("FastAPI", "Web", "fast api"),
    ("Django", "Web", "django rest framework,drf"),
    ("Flask", "Web", "flask"),
    ("Spring Boot", "Web", "springboot,spring"),
    ("HTML", "Web", "html5"),
    ("CSS", "Web", "css3,tailwind,tailwindcss,tailwind css"),
    ("REST API", "Web", "restful,rest apis,restful api"),
    ("GraphQL", "Web", "gql"),

    # Databases
    ("SQL", "Databases", "structured query language,tsql,plsql"),
    ("PostgreSQL", "Databases", "postgres,psql"),
    ("MySQL", "Databases", "mysql"),
    ("MongoDB", "Databases", "mongo,nosql"),
    ("Redis", "Databases", "redis cache"),
    ("Elasticsearch", "Databases", "elastic,elk"),
    ("SQLite", "Databases", "sqlite3"),

    # Cloud / DevOps
    ("AWS", "Cloud / DevOps", "amazon web services,ec2,s3,lambda"),
    ("Azure", "Cloud / DevOps", "microsoft azure"),
    ("GCP", "Cloud / DevOps", "google cloud,google cloud platform"),
    ("Docker", "Cloud / DevOps", "containers,dockerfile"),
    ("Kubernetes", "Cloud / DevOps", "k8s"),
    ("Git", "Cloud / DevOps", "github,gitlab,version control"),
    ("CI/CD", "Cloud / DevOps", "github actions,jenkins,gitlab ci"),
    ("Linux", "Cloud / DevOps", "ubuntu,unix"),
    ("Nginx", "Cloud / DevOps", "reverse proxy"),
    ("Terraform", "Cloud / DevOps", "iac"),

    # Soft Skills
    ("Communication", "Soft skills", "verbal communication,written communication,presentation"),
    ("Leadership", "Soft skills", "team lead,mentoring,people management"),
    ("Problem Solving", "Soft skills", "analytical thinking,critical thinking"),
    ("Teamwork", "Soft skills", "collaboration,cross-functional"),
    ("Agile", "Soft skills", "scrum,kanban,sprint planning"),
]

TARGET_ROLE_KEYWORDS: dict[str, list[str]] = {
    "Data Scientist": [
        "Python", "SQL", "Machine Learning", "Statistics", "Pandas",
        "NumPy", "scikit-learn", "TensorFlow", "Docker", "AWS",
    ],
    "ML Engineer": [
        "Python", "PyTorch", "TensorFlow", "Machine Learning", "Deep Learning",
        "Natural Language Processing", "Docker", "Kubernetes", "FastAPI", "AWS",
    ],
    "Data Analyst": [
        "SQL", "Excel", "Python", "Tableau", "Power BI",
        "Data Analysis", "Statistics", "Pandas", "Communication",
    ],
    "Backend Developer": [
        "Python", "FastAPI", "Django", "SQL", "PostgreSQL",
        "Redis", "Docker", "REST API", "Git", "Linux",
    ],
    "Full Stack Developer": [
        "JavaScript", "TypeScript", "React", "Node.js", "Python",
        "SQL", "PostgreSQL", "HTML", "CSS", "Docker", "Git",
    ],
    "Frontend Developer": [
        "JavaScript", "TypeScript", "React", "HTML", "CSS",
        "REST API", "Git", "Problem Solving",
    ],
    "DevOps Engineer": [
        "Docker", "Kubernetes", "AWS", "Linux", "CI/CD",
        "Terraform", "Nginx", "Bash", "Python", "Git",
    ],
}

LEARNING_RESOURCES_BY_CATEGORY: dict[str, list[str]] = {
    "Programming": [
        "Official language documentation & interactive exercises",
        "Algorithms & clean code practice track (e.g., Exercism / LeetCode)",
    ],
    "Data / ML": [
        "Applied ML / Data Science specialization & Kaggle hands-on notebooks",
        "Model evaluation & feature engineering project",
    ],
    "Databases": [
        "Relational schema design, indexing & query optimization course",
        "Hands-on SQL/NoSQL administration lab",
    ],
    "Cloud / DevOps": [
        "Cloud practitioner / containerization & CI/CD pipeline lab",
        "Deploy a multi-service Dockerized app with automated tests",
    ],
    "Web": [
        "Full-stack REST API & modern UI component architecture course",
        "Build and deploy an end-to-end CRUD web application",
    ],
    "Soft skills": [
        "Technical writing, stakeholder communication & Agile workshop",
        "Structured STAR-method project storytelling practice",
    ],
}


def get_learning_suggestions(skill_name: str, category: str) -> list[str]:
    """Return learning resource categories for a missing skill (FR-7.2)."""
    base = LEARNING_RESOURCES_BY_CATEGORY.get(
        category,
        ["Focused online course and hands-on portfolio project"],
    )
    return [f"{skill_name}: {item}" for item in base]
