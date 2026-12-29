# Isolation test plan

Two communities, Delhi and Pune, each with its own people and
events. Every row needs one allowed test and one refused
test. A refusal answers 404, so it does not confirm that the
other community's record exists.

| Boundary | Refused test |
|---|---|
| Pages | Delhi's draft opened on Pune's address |
| Admin | A community administrator opens the admin |
| API | A Pune organizer edits a Delhi event |
| Media | Delhi's draft cover from Pune's address |
| Tasks | A task given Delhi's event and Pune's rows |
| Webhooks | A Delhi event queued to Pune's endpoint |
| Cache | A Delhi total read under Pune |
| Live updates | A Pune page joins a Delhi event group |
| Search, sitemap | Delhi's event listed by Pune |
| Exports | Delhi's attendees in Pune's file |
| Report numbers | "Returning" counts Delhi attendance |
| Email links | A Delhi email links to Pune's address |
| Activity log | Pune reads Delhi's rows |
| Database role | The app role tries to alter a table |
| Restore | Restoring Delhi changes Pune's rows |

Also tested: exactly one owner per community; a transfer
offered to a non-administrator, expired, withdrawn, or
accepted twice at once; an owner who tries to close the
account or leave.

Run the database tests as the application's own role once it
exists (Chapter 70): a superuser ignores row security.
