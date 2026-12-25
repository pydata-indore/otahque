// Chapter 54: live updates for an event's pages. One
// WebSocket per page: places left for everyone, the
// announcement banner for members holding a place, the
// door's count for organizers. While it is open, htmx's
// 30-second polling is skipped; when it fails, polling
// carries on, and the label says so.
const root = document.querySelector('[data-live]');
// Chapter 61: the words, in the page's language, from the
// page itself (events/detail.html).
const words = root ? root.dataset : {};
let failures = 0;

function say(text, mode) {
  root.hidden = false;
  root.dataset.mode = mode;
  root.textContent = text;
}

// Places left, drawn as events/places.html draws them.
function places(message) {
  const target = document.getElementById('places-left');
  if (!target) {
    return;
  }
  const shown = document.createElement('span');
  if (message.status === 'cancelled') {
    shown.className = 'places badge badge-error';
    shown.textContent = words.sayCancelled;
  } else if (message.left > 0) {
    shown.className = 'places inline-flex items-center gap-2'
      + ' text-sm';
    const bar = document.createElement('progress');
    bar.className = 'progress progress-primary w-20';
    bar.value = message.left;
    bar.max = message.capacity;
    bar.setAttribute('aria-hidden', 'true');
    shown.append(bar, words.sayLeft
      .replace('{left}', message.left)
      .replace('{total}', message.capacity));
  } else {
    shown.className = 'places badge badge-warning';
    shown.textContent = words.sayFull;
  }
  target.replaceChildren(shown);
  changed(target);
}

// A new announcement, for members holding a place.
function announcement(message) {
  const banner = document.getElementById('live-banner');
  if (!banner) {
    return;
  }
  const title = document.createElement('strong');
  title.textContent = words.sayNew;
  const body = document.createElement('p');
  body.textContent = message.body;
  banner.replaceChildren(title, body);
  banner.hidden = false;
  changed(banner);
}

// The door's count, for organizers.
function door(message) {
  const count = document.querySelector('#door-count strong');
  if (!count) {
    return;
  }
  count.textContent = `${message.came} of ${message.held}`;
  changed(count);
}

// A brief highlight; CSS skips it for reduced motion.
function changed(element) {
  element.classList.remove('live-changed');
  void element.offsetWidth;
  element.classList.add('live-changed');
}

const handlers = {places, announcement, door};

function connect() {
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws';
  const socket = new WebSocket(
    `${scheme}://${location.host}${root.dataset.live}`);
  socket.addEventListener('open', () => {
    failures = 0;
    document.body.dataset.live = 'on';
    say(words.sayLive, 'live');
  });
  socket.addEventListener('message', (event) => {
    const message = JSON.parse(event.data);
    const handle = handlers[message.type];
    if (handle) {
      handle(message);
    }
  });
  socket.addEventListener('close', () => {
    delete document.body.dataset.live;
    failures += 1;
    say(words.sayPoll, 'poll');
    // Wait longer after each failure, up to a minute,
    // with jitter, so pages do not all return at once.
    const wait = Math.min(60000, 1000 * 2 ** failures);
    setTimeout(connect, wait / 2 + Math.random() * wait / 2);
  });
}

// While the socket is open, skip htmx's polling.
document.addEventListener('htmx:beforeRequest', (event) => {
  const polling = event.detail.elt.hasAttribute('data-poll');
  if (polling && document.body.dataset.live === 'on') {
    event.preventDefault();
  }
});

if (root && 'WebSocket' in window) {
  connect();
}
