# Deployment plan: AWS EKS, Jenkins and Trivy

This is the plan only: what to build, in which order, and how to know each part is finished. The files
and commands are in [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md). Use that when you start building.

**Status:** planned. Nothing is deployed yet.

## Goal

When you merge code into `main`, it is tested, checked for security problems, and put on the live site
automatically. If something is wrong, the release stops and the old version keeps running.

## The big picture

| Order | What happens | Where |
|---|---|---|
| 1 | You push code | GitHub |
| 2 | The code is scanned for known security problems and leaked passwords | Jenkins + Trivy |
| 3 | Backend and frontend tests run | Jenkins |
| 4 | Two Docker images are built | Jenkins |
| 5 | Both images are scanned | Jenkins + Trivy |
| 6 | The images are stored | Amazon ECR |
| 7 | The database is updated | Amazon EKS |
| 8 | The new version replaces the old one | Amazon EKS |
| 9 | Customers use the site over HTTPS | Your domain |

A push to `dev` runs steps 1 to 5. A merge to `main` runs all of them.

## What each tool does

| Tool | Job |
|---|---|
| **Docker** | Packs the app with everything it needs to run |
| **Jenkins** | Runs all the steps automatically |
| **Trivy** | Finds known security problems and stops a bad release |
| **Amazon ECR** | Stores your Docker images |
| **Kubernetes (Amazon EKS)** | Keeps the app running, restarts it if it fails, replaces versions |
| **AWS Certificate Manager** | Gives you a free HTTPS certificate |

## Decisions already made

| Topic | Choice | Why |
|---|---|---|
| Cloud | AWS, Mumbai region | You chose AWS. Mumbai suits customers in India |
| Kubernetes | EKS in Auto Mode | You chose EKS. Auto Mode means AWS manages servers, disks and the load balancer |
| Jenkins | Its own small server | You can switch it off when you are not deploying |
| Database at first | MariaDB inside the cluster | Simple and cheap for learning |
| Database for real customers | Amazon RDS | Makes daily backups by itself |
| Deploy rule | Only `main` deploys | `dev` stays safe for experiments |

## Decisions you still need to make

| Question | When |
|---|---|
| Which domain name will you use? | Before phase 3, because the frontend is built with it |
| Is EKS available on your AWS free plan, or do you need the paid plan? | Phase 2 |
| Is this for practice, or for a site that stays online? | Before phase 4, because of the cost |

## Cost

EKS costs money every hour it exists, even without visitors.

| Use | Approximate cost |
|---|---|
| Practice: create it, use it for 4 hours, delete it | $1 to $2 for each session |
| Always online | About $180 a month |
| Jenkins server | $0.05 to $0.10 for each hour it runs |
| Domain name | A yearly fee, depends on the name |

New AWS accounts get [$100 in credits, and up to $100 more](https://aws.amazon.com/free/).
**Recommendation:** practise with short sessions first. Go always online only when you have customers.

## Phases

### Phase 1. Docker images

- **Goal:** the backend and frontend run in Docker on your own computer.
- **Work:** add a test step to the backend image, create the frontend image, repair the npm lock file
  for Linux.
- **You learn:** images, containers, build stages.
- **Needs:** Docker Desktop. No AWS account and no cost.
- **Done when:** both containers run and the home page shows **Backend: OK**.

### Phase 2. AWS account and tools

- **Goal:** a safe account, ready to use.
- **Work:** turn on MFA, set a budget alert, create your own admin user, install the AWS tools, repair
  the Windows Path so that `ssh` works.
- **You learn:** AWS users, permissions and billing.
- **Needs:** a payment card for the AWS account.
- **Done when:** you are signed in from your computer and the budget alert exists.

### Phase 3. Image storage

- **Goal:** your images are stored in AWS.
- **Work:** create two private repositories in ECR, build with your real domain, upload both images.
- **You learn:** image versions and registries.
- **Needs:** phases 1 and 2, and your domain name.
- **Done when:** both images appear in the ECR console.

### Phase 4. Kubernetes cluster

- **Goal:** an empty cluster that works.
- **Work:** create the EKS cluster and tell it which disks to use.
- **You learn:** clusters, nodes, storage.
- **Needs:** phase 2. **Billing starts here.**
- **Done when:** your computer can talk to the cluster.

### Phase 5. Database and secrets

- **Goal:** MariaDB runs in the cluster with random passwords.
- **Work:** create the secrets, start the database with its own disk.
- **You learn:** secrets, and apps that keep data.
- **Needs:** phase 4.
- **Done when:** the database is running and ready.

### Phase 6. First deployment by hand

- **Goal:** your app runs on AWS.
- **Work:** describe the settings, the database update, the backend and the frontend to Kubernetes, then
  deploy them yourself.
- **You learn:** deployments, services, health checks. This is the most important phase.
- **Needs:** phases 3 and 5.
- **Done when:** the backend in the cluster answers that it is healthy.

### Phase 7. Domain and HTTPS

- **Goal:** customers can open the site safely.
- **Work:** request the certificate, create the load balancer, point your domain at it.
- **You learn:** DNS, certificates, routing.
- **Needs:** phase 6.
- **Done when:** you can sign in on your domain and stay signed in after a reload.

### Phase 8. Jenkins server

- **Goal:** Jenkins is ready and protected.
- **Work:** create the server, install Jenkins and Docker, give it only the rights it needs.
- **You learn:** servers, SSH, limited permissions.
- **Needs:** phase 2 for the server, phase 4 for its cluster access.
- **Done when:** you can open Jenkins through SSH, and it is not reachable from the internet.

### Phase 9. The pipeline

- **Goal:** releases happen by themselves.
- **Work:** describe the steps from "The big picture" to Jenkins and connect it to GitHub.
- **You learn:** CI/CD and security scanning.
- **Needs:** phases 7 and 8.
- **Done when:** a merge to `main` changes the live site, and a broken test on `dev` stops the build.

### Phase 10. Backups and clean-up

- **Goal:** you can recover your data and control the cost.
- **Work:** back up the database, restore it once as a test, practise deleting everything.
- **You learn:** recovery and cost control.
- **Needs:** phase 6.
- **Done when:** a restored backup works, and nothing that costs money is left after a clean-up.

## Order of work

- **Start now:** phase 1. It is free and does not depend on the menu feature.
- **Then:** phases 2 to 7, one at a time.
- **Automate last:** phases 8 and 9. Deploy by hand first, or you debug two new things at once.
- **Any time after phase 6:** phase 10.

## Risks

| Risk | How the plan handles it |
|---|---|
| A surprise AWS bill | Budget alert before anything else, short practice sessions, clean-up in phase 10 |
| Someone takes over Jenkins | Not on the internet, limited rights, no builds from strangers' pull requests |
| Passwords leak from the public repository | Secrets live only in AWS and Kubernetes, and Trivy checks the code |
| An infected copy of Trivy, as [happened in March 2026](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23) | One exact, verified version is used |
| A bad release | Tests and scans stop it, and the previous version can be restored |
| Data is lost when the cluster is deleted | Backup first. Move to RDS before you have real customers |

## Progress

- [ ] Phase 1. Docker images
- [ ] Phase 2. AWS account and tools
- [ ] Phase 3. Image storage
- [ ] Phase 4. Kubernetes cluster
- [ ] Phase 5. Database and secrets
- [ ] Phase 6. First deployment by hand
- [ ] Phase 7. Domain and HTTPS
- [ ] Phase 8. Jenkins server
- [ ] Phase 9. The pipeline
- [ ] Phase 10. Backups and clean-up
