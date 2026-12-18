FROM python:3.14-alpine AS build

WORKDIR /src
COPY scripts/build_site.py scripts/build_site.py
COPY src/site_builder/ src/site_builder/
COPY site/ site/
ARG SITE_ORIGIN=https://rsvina.com
RUN python scripts/build_site.py --origin "$SITE_ORIGIN" --output /release \
    && printf 'rsvina-ok\n' > /release/healthz

FROM python:3.14-alpine AS inquiries
WORKDIR /app
COPY scripts/inquiries.py scripts/inquiries.py
COPY src/inquiry_service/ src/inquiry_service/
RUN ln -s scripts/inquiries.py /app/inquiries.py \
    && install -d -o nobody -g nobody /data
USER nobody
CMD ["python", "/app/inquiries.py", "serve"]

FROM nginx:stable-alpine AS website

COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /release/ /srv/rsvina/
EXPOSE 8080
