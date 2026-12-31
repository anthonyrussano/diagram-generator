-------------------------- MODULE Collection --------------------------
\* One default CLI run. Collapse all collectors into their combined outcome.
VARIABLES phase, graph, gaps, reported, zip
vars == <<phase, graph, gaps, reported, zip>>

Init == /\ phase = "select"
        /\ zip \in BOOLEAN
        /\ graph = FALSE /\ gaps = FALSE /\ reported = FALSE

Select == /\ phase = "select"
          /\ phase' \in {"collect", "empty"}
          /\ UNCHANGED <<graph, gaps, reported, zip>>

Collect == /\ phase = "collect"
           /\ graph' \in BOOLEAN
           /\ gaps' \in BOOLEAN
           /\ phase' = IF graph' THEN "write" ELSE "empty"
           /\ UNCHANGED <<reported, zip>>

Export == /\ phase = "write"
          /\ phase' \in {"review", "failed"}
          /\ UNCHANGED <<graph, gaps, reported, zip>>

Review == /\ phase = "review"
          /\ reported' = gaps
          /\ phase' = IF zip THEN "archive" ELSE "done"
          /\ UNCHANGED <<graph, gaps, zip>>

Archive == /\ phase = "archive"
           /\ phase' = "done"
           /\ UNCHANGED <<graph, gaps, reported, zip>>

Done == /\ phase \in {"empty", "failed", "done"}
        /\ UNCHANGED vars

Next == Select \/ Collect \/ Export \/ Review \/ Archive \/ Done

OutputRequiresGraph == phase \in {"write", "review", "archive", "done"} => graph
ReportsBeforeZip == phase \in {"archive", "done"} => (reported = gaps)
OnlyRequestedZip == phase = "archive" => zip
=======================================================================
