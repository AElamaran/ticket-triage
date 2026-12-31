# Proposal

IT support staff lose time reading and routing tickets by hand. This prototype uses a custom ML model to
recommend the resolving team, and a managed foundation model on Microsoft Azure to draft a summary and
handover note for the engineer who takes the ticket. It uses synthetic tickets with fabricated personal
details. If the foundation model is unavailable or returns unsafe output, handover could be delayed or
misleading, so the system still shows the recommended team, uses a safe template and flags the ticket for
human review.
