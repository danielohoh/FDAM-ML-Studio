# FDAM ML Studio - container image
# TODO(MVP-5): build out the production image per docs/spec.md section 29.
FROM python:3.11-slim

WORKDIR /app

# Placeholder - MVP-5 will copy source, install deps, and configure entrypoint.
CMD ["python", "-c", "print('Dockerfile is a placeholder. Implement in MVP-5.')"]
