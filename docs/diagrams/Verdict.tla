--------------------------- MODULE Verdict ---------------------------
\* Model the Python wrapper, treating the checker and renderer as external.
VARIABLES phase, verdict, requested, chart, code
vars == <<phase, verdict, requested, chart, code>>

Init == /\ phase = "check"
        /\ requested \in BOOLEAN
        /\ chart = FALSE
        /\ verdict = "pending" /\ code = "pending"

Check == /\ phase = "check"
         /\ verdict' \in {0, 1}
         /\ chart' \in BOOLEAN
         /\ phase' = "report"
         /\ UNCHANGED <<requested, code>>

\* 2 is the usual tool failure. The runtime launcher can also return 127.
CheckerError == /\ phase = "check"
                /\ phase' = "checkerError"
                /\ code' \in {2, 127}
                /\ UNCHANGED <<verdict, requested, chart>>

Render == /\ phase = "report" /\ requested /\ chart
          /\ phase' = "render"
          /\ UNCHANGED <<verdict, requested, chart, code>>

RenderError == /\ phase = "render"
               /\ phase' = "renderError"
               /\ code' = 2
               /\ UNCHANGED <<verdict, requested, chart>>

Ready == /\ (phase = "report" /\ ~(requested /\ chart)) \/ phase = "render"
         /\ phase' = "result"
         /\ UNCHANGED <<verdict, requested, chart, code>>

Return == /\ phase = "result"
          /\ phase' = "done"
          /\ code' = verdict
          /\ UNCHANGED <<verdict, requested, chart>>

Done == /\ phase \in {"done", "checkerError", "renderError"}
        /\ UNCHANGED vars

Next == Check \/ CheckerError \/ Render \/ RenderError \/ Ready \/ Return \/ Done

RenderNeedsChart == phase = "render" => (requested /\ chart /\ verdict \in {0, 1})
PreserveVerdict == phase = "done" => (code = verdict /\ code \in {0, 1})
ErrorsAreDistinct == phase \in {"checkerError", "renderError"} => code \notin {0, 1}
======================================================================
