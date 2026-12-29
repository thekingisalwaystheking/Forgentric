# Forgentric · Canvas dashboard

This is a redesign of the signed-in developer workspace, featuring an original winter landscape and reflective glass panels, compact top navigation, a bento-grid overview and a visual widget studio. The public landing page, projects, team permissions, staff features and existing data remain intact.

![Canvas overview, rendered from a local demonstration workspace](screenshots/dashboard-canvas.webp)

The screenshots use a local synthetic demonstration workspace, not a real user's tasks or performance metrics.

## Quick capture

Enter plain-language commands, such as:

> Build Cultivation World this morning, then test Ranked Arena UI tomorrow at 4 PM high priority.

![Quick capture task preview](screenshots/dashboard-capture.webp)

Review the extracted title, project, due date, scheduled time and priority, then save the batch. The parser runs within Forgentric without an external AI service, token or subscription. Ambiguous projects must be selected in the preview. Common scheduling phrases are supported, not unrestricted AI reasoning.

## Widget studio

![Visual widget studio with miniature previews](screenshots/widget-studio.webp)

Enable, disable and reorder 13 widgets using drag handles or keyboard-accessible arrow buttons. Preferences are saved to the signed-in account:

- Daily plan, weekly progress, growth & score, project map, workload mix, activity heatmap, project atlas, team pulse, focus time, milestones, coming up, assigned tasks and recently added.
- The weekly chart shows creations and recorded completions for 7, 14 or 28 days, with a readable numerical table.
- Current score = the fraction of active accessible tasks marked done; growth points = 10 per currently completed task. Reopening a task changes the score and points.
- Weekly completion dates are recorded going forward; no historical dates are fabricated.
- Team pulse uses only projects and teams the signed-in user can access.
- Focus time is manually logged per project and private to the signed-in user.

Migrations add nullable scheduled and completion fields and two account-scoped tables without deleting existing rows. The dashboard and studio adapt to mobile screens.

## Preview locally

From this branch, install the existing dependencies and run:

```sh
python -m pip install -r requirements.txt
python -m flask --app app:create_app run
```

Sign in or create a local account. The existing desktop launcher remains compatible. This branch does not publish a new Windows executable or modify the public website. The other functional pages retain their existing layout.
