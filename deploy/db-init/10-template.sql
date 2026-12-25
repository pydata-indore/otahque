-- The test template (Chapter 32, D32.7): the builtin C.UTF-8 locale,
-- so text sorts the same on every machine. Tests copy this database.
CREATE DATABASE otahque_template
  WITH TEMPLATE template0 ENCODING 'UTF8'
  LOCALE_PROVIDER builtin BUILTIN_LOCALE 'C.UTF-8';
