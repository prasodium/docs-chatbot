# Lumenvale Labs - Engineering Handbook

Version 5.0, effective 1 January 2027. Owner: Engineering leadership.

This handbook describes how engineering teams at Lumenvale Labs build, ship and run the Lumenvale Insight platform. It applies to all engineers, engineering managers and contractors working in engineering.

## Technology stack

- Frontend: TypeScript and React.
- Backend services: Go, with some Python for data pipelines.
- Data: PostgreSQL for application data and a columnar warehouse for analytics.
- Infrastructure: Kubernetes on AWS, managed with Terraform.
- New languages, databases or major frameworks need an architecture decision record (ADR) approved by the architecture group.

## Development workflow

Lumenvale Labs uses trunk-based development. Work on short-lived branches and merge into the main branch at least every 2 days. Large changes are hidden behind feature flags until they are ready.

Every change is merged through a pull request. Pull requests should be small: aim for fewer than 400 changed lines. The description explains what changed, why, and how it was tested, and links the ticket.

## Code review

- Every pull request needs at least 1 approval from another engineer.
- Changes to authentication, payments, permissions or infrastructure need 2 approvals, one of them from a code owner.
- Reviewers respond within 1 working day.
- The author merges after approval and after all checks pass; nobody merges their own unreviewed code.
- Review the code, not the person. Explain why a change is needed, and mark minor suggestions as optional.

## Testing and continuous integration

All pull requests run the CI pipeline: build, linting, unit tests, integration tests and secret scanning. A pull request cannot be merged while any check fails. New code should have at least 80% unit test coverage. Bugs are fixed with a test that reproduces them.

## Releases and deployment

Merged changes deploy automatically to the staging environment. Production deployments happen Monday to Thursday, and on Friday before 12:00. There are no production deployments on Friday after 12:00, at weekends, or during the end-of-year change freeze from 20 December to 2 January, except for urgent fixes approved by the on-call lead.

Every deployment can be rolled back in less than 10 minutes. If a deployment causes errors, roll back first and investigate afterwards.

## On-call

Each service team runs a weekly on-call rotation, with handover every Monday at 10:00. Engineers join the rotation after 3 months in the team.

- The on-call engineer acknowledges a SEV1 page within 15 minutes and a SEV2 page within 30 minutes, at any time of day.
- On-call engineers receive an on-call stipend of $300 per week.
- If you are paged between 22:00 and 07:00, take the next morning off.
- Swap shifts in the on-call tool and tell your team; you remain on call until the swap is confirmed.

## Incident severity

| Severity | Meaning | Response |
|---|---|---|
| SEV1 | Platform down or customer data at risk | Page on-call at once; incident commander assigned; customer status page updated every 30 minutes |
| SEV2 | Major feature broken for many customers | Page on-call; fix or workaround within 4 hours |
| SEV3 | Minor feature broken or degraded performance | Fix within 5 working days |
| SEV4 | Cosmetic issue or small bug | Add to the team backlog |

Any incident involving customer data must also be reported to the Security Team within 1 hour, as required by the IT Security Policy.

## Postmortems

SEV1 and SEV2 incidents require a written postmortem within 5 working days. Postmortems are blameless: they focus on what in the system allowed the failure, not on who made a mistake. Each postmortem lists action items with owners and due dates, and is shared with all of engineering.

## Dependencies and open source

Third-party libraries with MIT, Apache 2.0 or BSD licences may be used without review. GPL, AGPL and other copyleft licences require approval from the Legal Team before use. Dependencies are updated at least once a month, and critical security updates within 7 days.

Engineers may contribute to open-source projects during work time when it benefits the company's products, with their manager's approval. Personal open-source work is covered by the Code of Conduct.

## Documentation

Each service has a README with how to run it locally, how to deploy it and who owns it. Significant technical decisions are recorded as ADRs in the repository. Runbooks for alerts are linked from the alert itself.

## Hack weeks and learning

Engineering holds a hack week twice a year, in April and October, when engineers work on ideas of their choice. Engineers can also use the learning budget and learning days described in the Benefits and Compensation policy.

## Equipment

Engineers receive a laptop with at least 32 GB of memory and an external monitor. Laptops are replaced every 3 years, as stated in the IT Security Policy.
