# Takes a server that was built with BLOOD_CPU=generic, because the cluster may have other CPUs.
FROM gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd
COPY server /server
ENV HOST=0.0.0.0
EXPOSE 8080
ENTRYPOINT ["/server"]
