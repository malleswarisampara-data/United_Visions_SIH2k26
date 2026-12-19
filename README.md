# United Voices — Final Hackathon Demo Build

This build contains the complete Citizen → Government → University → Industry → Funding → Prototype → Testing → Pilot → Scale-up → Final Implementation → Closure workflow.

## Run

1. Open Terminal in this project folder.
2. If you used an older copy of United Voices, reset the demo database first:

```bash
python reset_demo.py
```

3. Start the application:

```bash
python app.py
```

4. Open:
   https://united-visions-sih2k-c6ad2.containers.snapdeploy.app

The new application port is **5000**.

## Demo OTP

OTP for the demo accounts is **123456**.

| Role | Mobile |
|---|---|
| Government | 9000000001 |
| Industry | 9000000002 |
| DemoUniversity | 9000000009 |
| BIT Mesra | 9000000010 |
| NIT Jamshedpur | 9000000011 |
| Birsa Agricultural University | 9000000012 |
| IIT (ISM) Dhanbad | 9000000013 |
| Central University of Jharkhand | 9000000014 |
| Citizen | 9000000015 |

## Complete demo sequence

1. Citizen submits a problem.
2. Government validates it.
3. Government selects a recommended university OR types any university name.
4. Once assigned, the university name is locked and shown as **ASSIGNED UNIVERSITY** on the challenge page.
5. University receives an assignment notification, forms a team and submits a proposal.
6. Industry receives the proposal notification and can respond with support details.
7. Industry clicks **AGREE TO COLLABORATE**.
8. University sees **INDUSTRY AGREED** and confirms the agreement.
9. Government receives the joint-proposal/funding notification.
10. Government enters an amount and clicks **APPROVE FUNDING**. The amount and **FUNDING APPROVED** status are visible on the challenge page.
11. University creates prototype/testing milestones.
12. Milestones can be moved through Pending → In Progress → Completed without breaking the workflow.
13. After all milestones are completed, University clicks **Testing & Validation Complete**.
14. Government and Industry receive **TESTING COMPLETED** notifications.
15. Government clicks **APPROVE PILOT**.
16. Government starts **Scale-up**.
17. Government starts **Final Implementation**.
18. Government clicks **MARK COMPLETED & CLOSED**.
19. University, Industry and Citizen receive completion notifications.

## Visibility improvements

- The current stage is shown directly on the challenge page.
- The progress bar reflects the actual workflow stage.
- The assigned university remains visibly locked after assignment.
- Funding amount and funding decision are shown on the project page.
- Industry agreement is shown as a visible project status, not only as a notification.
- Testing completion, pilot approval, scale-up, final implementation and closure are all visible statuses.
- A Workflow Audit Trail records every major action with actor, status, message and time.
- Multiple demo university partners are included.

## Important

This is a local hackathon/demo build. The OTP is intentionally fixed for demonstration and should not be used for production authentication.
