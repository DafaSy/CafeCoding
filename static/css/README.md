# CSS migration guide

This folder is the replacement for the old root-level stylesheet collection.

- `tokens.css`: shared colors, spacing-related primitives, and shadows.
- `base.css`: reset and typography/layout primitives shared by modern pages.
- `components.css`: reusable UI components such as buttons.
- `pages/`: styles scoped to a single page. Completed migrations are `pages/home.css`, `pages/login.css`, `pages/admin-register.css`, `pages/about.css`, `pages/mentor.css`, `pages/classes.css`, `pages/forum.css`, `pages/dashboard.css`, `pages/admin.css`, `pages/admin-inbox.css`, `pages/curriculum.css`, `pages/course-content.css`, `pages/contact.css`, `pages/transaction.css`, `pages/transaction-review.css`, `pages/admin-transactions.css`, and `pages/profile.css`.

Legacy CSS files remain in `static/` temporarily because other templates still depend on their global selectors. Migrate a page, validate it, then remove only the now-unused legacy references.
