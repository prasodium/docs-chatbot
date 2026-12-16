# Sahyadri Softworks - Engineering Handbook

Version 1.0, effective 1 January 2027. Owner: Engineering leadership. All times are in IST.

This handbook describes how engineering teams at Sahyadri Softworks build, ship and run KhataFlow. It applies to all engineers, engineering managers, interns and contractors working in engineering.

## Technology stack

- Web frontend: TypeScript and React. Mobile apps: React Native, with full support for Hindi, Marathi, Tamil and Telugu.
- Backend services: Go and Java (Spring Boot), with Python for data pipelines.
- Data: PostgreSQL for application data and a columnar warehouse for reports.
- Infrastructure: Kubernetes on AWS in the Mumbai and Hyderabad regions, managed with Terraform.
- Integrations: GST e-invoicing (IRP) and e-way bill APIs, UPI payment links and bank statement imports.
- New languages, databases or major frameworks need an architecture decision record (ADR) approved by the architecture group.

## Development workflow

Sahyadri Softworks uses trunk-based development. Work on short-lived branches and merge into the main branch at least every 2 days. Large changes are hidden behind feature flags until they are ready.

Every change is merged through a pull request. Pull requests should be small: aim for fewer than 400 changed lines. The description explains what changed, why, and how it was tested, and links the Jira ticket.

## Code review

- Every pull request needs at least 1 approval from another engineer.
- Changes to authentication, payments, GST calculations, permissions or infrastructure need 2 approvals, one of them from a code owner.
- Reviewers respond within 1 working day.
- Nobody merges their own unreviewed code.
- Review the code, not the person. Explain why a change is needed, and mark minor suggestions as optional.

## Testing and continuous integration

All pull requests run the CI pipeline: build, linting, unit tests, integration tests and secret scanning. A pull request cannot be merged while any check fails. New code should have at least 80% unit test coverage. Tax calculation code needs 100% coverage, including tests for every GST rate slab. Bugs are fixed together with a test that reproduces them.

## Releases and deployment

Merged changes deploy automatically to the staging environment. Production deployments happen Monday to Thursday between 10:00 and 17:00, and on Friday before 13:00. There are no production deployments at weekends or on public holidays.

Because customers depend on KhataFlow to file GST returns, these periods have extra rules:

- GST filing window: from the 9th to the 13th and from the 18th to the 20th of every month, only bug fixes are deployed, and every change must be behind a feature flag.
- Financial year-end freeze: no deployments from 25 March to 5 April, except urgent fixes approved by the head of engineering.
- Diwali freeze: no deployments during Diwali week, from 27 October to 2 November 2027.

Every deployment can be rolled back in less than 10 minutes. If a deployment causes errors, roll back first and investigate afterwards.

## On-call

Each service team runs a weekly on-call rotation, with handover every Monday at 11:00. Engineers join the rotation after 3 months in the team.

- The on-call engineer acknowledges a SEV1 page within 15 minutes and a SEV2 page within 30 minutes, at any time of day.
- On-call engineers receive an on-call allowance of INR 5,000 per week.
- If you are paged between 23:00 and 07:00, start work late the next day or take a compensatory off.
- Swap shifts in the on-call tool and tell your team; you remain on call until the swap is confirmed.

## Incident severity

| Severity | Meaning | Response |
|---|---|---|
| SEV1 | KhataFlow down, invoices or e-invoices cannot be created, or customer data at risk | Page on-call at once; incident commander assigned; status page updated every 30 minutes |
| SEV2 | Major feature broken for many customers, such as GST return export | Page on-call; fix or workaround within 4 hours |
| SEV3 | Minor feature broken or slow performance | Fix within 5 working days |
| SEV4 | Cosmetic issue or small bug | Add to the team backlog |

Any incident involving customer data or a cyber attack must also be reported to the Information Security Team within 1 hour, as required by the IT Security Policy, so that CERT-In can be informed within 6 hours.

## Postmortems

SEV1 and SEV2 incidents require a written postmortem within 5 working days. Postmortems are blameless: they focus on what in the system allowed the failure, not on who made a mistake. Each postmortem lists action items with owners and due dates, and is shared with all of engineering.

## Dependencies and open source

Third-party libraries with MIT, Apache 2.0 or BSD licences may be used without review. GPL, AGPL and other copyleft licences need approval from the Legal Team. Dependencies are updated at least once a month, and critical security updates within 7 days.

Engineers may contribute to open-source projects during work hours when it benefits KhataFlow, with their manager's approval. Personal open-source work is covered by the Code of Conduct.

## Documentation

Each service has a README with how to run it locally, how to deploy it and who owns it. Significant technical decisions are recorded as ADRs in the repository. Runbooks are linked from every alert.

## Hack weeks and learning

Engineering holds a hack week twice a year, in January and July, when engineers work on ideas of their choice. Engineers can also use the learning budget and learning days described in the Benefits and Compensation policy and the HR handbook.

## Equipment

Engineers receive a laptop with at least 32 GB of memory and an external monitor for the office and for home. Laptops are replaced every 4 years, as stated in the IT Security Policy.
