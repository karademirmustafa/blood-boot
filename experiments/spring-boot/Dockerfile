# Only to compare the size of the image. Run from a folder with the built notes.jar.
FROM gcr.io/distroless/java25-debian13:nonroot@sha256:1824306a43ade0e23658a606e8b6bd4422778a5e5d437cfc7c4035dce32396ca
COPY notes.jar /notes.jar
ENTRYPOINT ["java", "-jar", "/notes.jar"]
