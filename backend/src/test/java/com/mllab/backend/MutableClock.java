package com.mllab.backend;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

public class MutableClock extends Clock {

    private Instant current;

    public MutableClock(Instant initial) {
        this.current = initial;
    }

    public void setInstant(Instant instant) {
        this.current = instant;
    }

    public void advanceSeconds(long seconds) {
        this.current = this.current.plusSeconds(seconds);
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return this;
    }

    @Override
    public Instant instant() {
        return current;
    }
}
