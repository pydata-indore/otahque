# Uploaded pictures (Chapter 42)

Status: proposed for review. Decisions D42.1-D42.7, N42.8,
N42.9 (DECISIONS.md).

## What can be uploaded

- Cover (Event.cover): uploaded by the event's
  organizers; seen like the event page.
- Gallery photo (EventPhoto.image): the same.
- Member photo (Profile.photo): uploaded by the member;
  seen by them, and by anyone who may see an event they
  organize.

At most 12 gallery photos per event, counted under the
event's lock; each needs a description (its alt text).
A copied event gets its own copy of the cover, and no
gallery.

## Checks, in order (events/images.py)

1. At most 5 MB (a validator; the web server's own limit
   is Chapter 63's).
2. Open the header only; refuse more pixels than Pillow's
   Image.MAX_IMAGE_PIXELS, before any pixel is decoded.
3. JPEG, PNG, or WebP only; SVG and GIF refused.
4. verify(), then decode, turn by EXIF orientation, and
   shrink to at most 1600 pixels.
5. Save a new copy: PNG if see-through, else JPEG. No
   metadata survives, so no GPS position.
6. A random name: covers/, gallery/, or photos/, then 32
   hexadecimal characters.

## Serving

Every file goes through config.views.media, which finds
the row that names the file and applies that row's rule.
A file no row names, and a file the viewer may not see,
are both 404. Public files may be cached for an hour;
private ones are checked again each time. MEDIA_URL is
never served directly.

## Deleting

A replaced or removed file is deleted after the change
commits; a rolled-back change keeps it. cleanup_media
deletes files no row names, older than an hour, with
--dry-run to list them first.

## Threat notes for Chapter 59

- A picture is untrusted input: decoding is the risky
  step, so the size and pixel checks come first.
- Pillow is a native library: keep it updated (its
  security releases), and pin it.
- Stored names never come from the member's file name.
- A file served from Otahque's own domain could run as a
  page if it were HTML; only re-encoded pictures are
  stored, and nosniff is sent.
- Members' photos are personal data: retention and
  deletion of an account's files are Chapter 65's.
- Not handled yet: malware scanning, a web server size
  limit (63), object storage with private buckets (63),
  attendee photos after an event, moderated (72).
