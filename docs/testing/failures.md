# What Otahque does when something fails

Each failure Otahque is built to survive: what should
happen, then the test that proves it, as app.module:
test, and the chapter that added it. Chapter 58 went
through the tests before writing new ones; the tests
marked 58 filled the gaps. Add a line with every failure
a new chapter handles.

## Mail and background work

- Mail server down at registration: place kept.
  events.test_email_failures:
  test_a_failed_send_keeps_the_place (43)
- A send fails: retried after 1, 5, 25 minutes.
  events.test_tasks:
  test_a_failure_is_retried_then_given_up (44)
- A task runs twice: one email.
  events.test_tasks: test_running_twice_sends_once (44)
- A change rolled back: nothing queued.
  events.test_tasks:
  test_a_rolled_back_change_queues_nothing (44)
- Worker stopped mid-task: marked failed, not rerun.
  events.test_stopped_worker:
  test_a_stuck_task_is_failed_not_run_again (58)
- Its email still queued: enqueued again.
  events.test_stopped_worker:
  test_the_email_is_enqueued_again (58)
- Its webhook still queued: enqueued again.
  events.test_stopped_worker:
  test_the_webhook_is_enqueued_again (58)

## Partners

- Partner hangs: a timeout is a failure, retried.
  integrations.test_sending:
  test_a_timeout_is_a_failure (52)
- Partner asks to wait: Retry-After honoured.
  integrations.test_sending:
  test_retry_after_is_honoured (52)
- Partner fails every try: failed after seven.
  integrations.test_sending:
  test_failed_after_seven_tries (52)
- Twenty messages fail: the endpoint stops.
  integrations.test_sending:
  test_twenty_failed_messages_stop_the_endpoint (52)
- Partner answers 410 Gone: the endpoint stops.
  integrations.test_sending: test_gone_stops_the_endpoint
  (52)
- Its address is now inner: never called.
  integrations.test_sending:
  test_an_inner_address_now_is_never_called (52)
- Otahque's API busy, for a client: tried four times.
  api.test_client:
  test_timeouts_and_503_are_tried_four_times (51)

## The database

- Two members, one last place: one place.
  registrations.test_registrations:
  test_the_last_place_goes_to_one_member (33)
- A row locked too long: busy, nothing saved.
  registrations.test_registrations:
  test_busy_while_another_request_holds_it (33)
- A save from an old page: refused.
  events.test_events:
  test_a_save_from_an_old_page_is_refused (33)
- A lock timeout on an edit: busy, nothing saved.
  events.test_locking:
  test_a_busy_edit_says_so_and_saves_nothing (34)
- Two cancels and a newcomer: places counted right.
  registrations.test_races:
  test_two_cancels_and_a_newcomer (46)
- Two scans of one code: one check-in.
  registrations.test_races:
  test_two_scans_check_in_once (46)

## Caches

- No cache at all: the site works.
  events.test_cached_pages:
  test_the_site_works_without_a_cache (57)
- 'pages' table missing: the page works, a warning.
  config.test_cache_failures:
  test_the_event_page_works_without_its_cache (58)
- 'default' table missing: sign-in answers 503.
  config.test_cache_failures:
  test_sign_in_is_busy_without_its_records (58)
- 'throttles' table missing: the API answers 503.
  config.test_cache_failures:
  test_the_api_is_busy_without_its_counts (58)
- A cache table never made: otahque.E006.
  config.test_cache_failures:
  test_a_missing_table_is_an_error (58)

## Pages

- An unexpected error: the 500 page, with a reference.
  config.test_error_pages:
  test_the_page_and_the_log_name_the_reference (39)
- A strict cache down: the 503 page, Retry-After.
  config.test_error_pages:
  test_it_says_wait_and_links_back (58)
- A picture bomb uploaded: refused.
  events.test_images: test_a_decompression_bomb (42)
- A change rolled back: no live message.
  live.test_messages: test_a_rollback_tells_nobody (54)
- The live banner, in a browser: updates, no reload.
  live.test_browser:
  test_places_left_change_without_reload (58)

## Not covered here

The database itself unreachable (every page answers 500;
Chapter 66 alerts on it), attacks (Chapter 60), and load
(Chapter 67).
