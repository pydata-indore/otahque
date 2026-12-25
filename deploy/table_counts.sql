-- Row count of each public table (Chapter 63, Step 11).
-- Run with psql -tA -f, then compare the two lists.
SELECT table_name,
       (xpath('/row/c/text()',
              query_to_xml(format('select count(*) as c from %I',
                                  table_name),
                           false, true, '')))[1]::text AS rows
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
