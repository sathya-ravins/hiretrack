"""Fill one account with synthetic applications for demos, screenshots and the e2e
test. Every company name ends in "(demo)" so the data cannot be mistaken for a real
history. Reply times are drawn from exponential distributions with a fixed seed, so
two runs produce the same account.

usage: PYTHONPATH=src uv run python -m hiretrack.demo_seed demo@example.com
"""

import random
import sys
import uuid
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from hiretrack.config import get_settings
from hiretrack.db import make_engine, tenant_session
from hiretrack.models import (
    Application,
    Company,
    CompanySize,
    CvVersion,
    Stage,
    StageEvent,
    User,
)

CV_TEXTS = {
    "v1": "Data analyst. SQL, Excel and Tableau.\n- Built weekly sales reports\n- Cleaned CRM data",
    "v2": "Data engineer. Python, SQL and Airflow.\n"
    "- Built weekly sales pipelines\n"
    "- Cleaned CRM data",
    "v3": "Data engineer. Python, SQL and Dagster.\n"
    "- Cut the weekly sales pipeline from 3h to 40m\n"
    "- Moved CRM cleaning into dbt tests",
}
# Mean days to a reply, and the share of companies that ever reply, by size.
REPLY_PROFILE = {
    CompanySize.STARTUP: (4.0, 0.7),
    CompanySize.SMALL: (7.0, 0.6),
    CompanySize.MEDIUM: (10.0, 0.5),
    CompanySize.LARGE: (16.0, 0.4),
}
APPLICATIONS = 48


def _user_id(factory: sessionmaker[Session], email: str) -> uuid.UUID:
    with factory.begin() as session:
        user_id = session.scalar(select(User.id).where(User.email == email))
        if user_id is None:
            user = User(email=email)
            session.add(user)
            session.flush()
            user_id = user.id
        return user_id


def seed(factory: sessionmaker[Session], email: str, today: date) -> int:
    rng = random.Random(20261211)
    user_id = _user_id(factory, email)
    with tenant_session(factory, user_id) as session:
        # RLS limits these deletes to this account.
        session.execute(delete(Application))
        session.execute(delete(CvVersion))
        session.execute(delete(Company))
        versions = [
            CvVersion(user_id=user_id, label=label, body=body) for label, body in CV_TEXTS.items()
        ]
        session.add_all(versions)
        sizes = list(CompanySize)
        for i in range(APPLICATIONS):
            size = sizes[i % len(sizes)]
            company = Company(user_id=user_id, name=f"Company {i + 1:02d} (demo)", size=size)
            session.add(company)
            session.flush()
            applied = today - timedelta(days=rng.randint(3, 90))
            version = versions[min(i * len(versions) // APPLICATIONS, len(versions) - 1)]
            application = Application(
                user_id=user_id,
                company_id=company.id,
                cv_version_id=version.id,
                role_title="Data engineer",
                applied_on=applied,
            )
            session.add(application)
            session.flush()
            events = [
                StageEvent(
                    user_id=user_id,
                    application_id=application.id,
                    stage=Stage.APPLIED,
                    occurred_on=applied,
                )
            ]
            mean_days, reply_share = REPLY_PROFILE[size]
            reply_on = applied + timedelta(days=round(rng.expovariate(1 / mean_days)))
            if rng.random() < reply_share and reply_on <= today:
                stage = rng.choice([Stage.SCREENING, Stage.REJECTED, Stage.INTERVIEW])
                events.append(
                    StageEvent(
                        user_id=user_id,
                        application_id=application.id,
                        stage=stage,
                        occurred_on=reply_on,
                    )
                )
            session.add_all(events)
    return APPLICATIONS


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m hiretrack.demo_seed EMAIL")
    factory = sessionmaker(make_engine(get_settings().database_url), expire_on_commit=False)
    count = seed(factory, sys.argv[1].lower(), date.today())
    print(f"seeded {count} demo applications for {sys.argv[1]}")


if __name__ == "__main__":
    main()
