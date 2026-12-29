# Forgentric dashboard preview

This update replaces the signed-in overview with an original, snowy forest-inspired dashboard. The public landing page, projects, team permissions, staff features, and existing user data remain intact.

![Dashboard preview using a local demo account](screenshots/dashboard-next.webp)

## Quick capture

Enter plain-language commands, such as:

> Build Cultivation World this morning, then test Ranked Arena UI tomorrow at 4 PM high priority.

Review the extracted title, project, due date, scheduled time and priority, then save the batch. The parser runs within the Forgentric app without an external AI service, token, or subscription. Ambiguous projects must be selected in the preview. Common scheduling phrases are supported, not unrestricted AI reasoning.

## Widgets

![Widget manager using a local demo account](screenshots/widgets-next.webp)

Enable, disable and reorder 12 widgets in the widget manager. Preferences are saved to the signed-in account:
- Daily plan, weekly progress, project map, workload mix, project atlas, focus time, activity heatmap, team pulse, milestones, coming up, assigned tasks, and recently added.
- Current score = the fraction of active accessible tasks marked done; growth points = 10 per currently completed task. Reopening a task changes the score and points.
- Weekly completion dates are recorded going forward; no historical dates are fabricated.
- Team pulse uses only projects and teams the signed-in user can access.
- Focus time is manually logged per project and private to the signed-in user.

Migrations add nullable scheduled and completion fields and two new account-scoped tables without deleting existing rows.

## Preview locally

From this branch, install the existing dependencies and run:

```sh
python -m pip install -r requirements.txt
python -m flask --app app:create_app run
```

Sign in or create a local account. The existing desktop launcher remains compatible. This branch does not publish a new Windows executable or modify the public website.
