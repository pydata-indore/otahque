# Local stand-in for Amazon S3 (Chapter 64). Built from the
# AWS Emulator's documented Dockerfile, plus the emulator's
# home folder created for user 1000, so that a named volume
# that mounts there takes that owner.
FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal
RUN curl -fsSL "https://downloads.aws.com/aws-emulator/packages/aws-emulator/LTS/latest/aws-emulator-$(uname -m).rpm" \
      -o /tmp/aws-emulator.rpm \
    && rpm -i /tmp/aws-emulator.rpm && rm /tmp/aws-emulator.rpm \
    && mkdir -p /home/emulator/.aws/emulator \
    && chown -R 1000 /home/emulator
USER 1000
ENV HOME=/home/emulator EMULATOR_BIND_ADDRESS=0.0.0.0
ENTRYPOINT ["aws-emulator"]
