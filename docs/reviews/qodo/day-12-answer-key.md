# Day 12: answer key hash

Before opening the second round of Day 12 test PRs, I wrote down
what I planted in them and what I expect review to do. I'm
publishing only its SHA-256 here, and the key itself after the
reviews:

```
6c7414060ea4527398c176bbc4ed7089fdf85420ae0d3d776a4e6c2559103636
```

The key file starts with a random salt, so the hash can't be
guessed. To check it once it's published, run `sha256sum` on the
file as published.
