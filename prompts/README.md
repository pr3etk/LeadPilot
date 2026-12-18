# Prompt pack

v1 requests direct structured extraction. v2 adds evidence boundaries, an example, ambiguity and multilingual guidance. Use the same model and dataset in both runs. The authoritative schema is Fields in qualify.py. schema.json is the exported validation contract. The provider receives a compatible subset and local Pydantic validation rejects unexpected fields, long evidence or unsupported quotes. The repair step requests a fresh extraction from the original input after a failed attempt. After three attempts a conservative provisional result is held for human review.

The outbound templates in policy.py are approved strings for simulated communication. Neither prompt is allowed to decide a score, change status, access tools or write a customer reply. The model and prompt identifiers appear in activity history. Offline v1 and v2 are regex variants and do not use these prompts.
