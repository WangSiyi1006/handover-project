# ======================= TEAM DETAILS (complete before submission) =======================
# Brightspace group: TO BE FILLED BY THE GROUP
# Members (name, student number):
#   1. Hoang Ngo, STUDENT NUMBER TO BE FILLED
#   2. Siyi Wang, STUDENT NUMBER TO BE FILLED
#   3. Zihan Zhang, STUDENT NUMBER TO BE FILLED
# ==========================================================================================
"""SafeHold with a handover margin informed by the local queue.

Use the queue budget to bring forward a high-gain transfer when demand is
backed up. Require more radio improvement while the current link can
likely empty its queue in one step. Keep v1 gates during radio outage.
"""

import math
import statistics


CHANNEL_HZ = 20_000_000
LOAD_SCALE_UES = 50.0
# Limit the earlier trigger to one radio link monitoring hysteresis band.
RISK_BUFFER_DB = 2.0
OUT_OF_SYNC_DB = -8.0


class StudentPolicy:
    def reset(self, config: dict) -> None:
        self.risk_threshold_db = -6.0
        self.target_floor_db = -6.0
        self.min_gain_db = 6.0
        self.cooldown_ms = 1000
        # Instance switches support controlled offline ablations.
        self.use_inference = True
        self.use_cooldown = True
        self._last_request_ms = -1e12
        step = self._number(config.get("delta_t_ms"))
        self._step_ms = step if step is not None and step > 0 else 200.0

    @staticmethod
    def _number(value):
        try:
            number = float(value)
            return number if math.isfinite(number) else None
        except (TypeError, ValueError, OverflowError):
            return None

    def decide(self, observation: dict) -> dict:
        stay = {"action": "stay"}
        if observation.get("ho_phase", "idle") != "idle":
            return stay
        now = self._number(observation.get("time_ms"))
        serving = observation.get("serving_cell_id")
        serving_power = self._number(observation.get("serving_rsrp_dbm"))
        if now is None or serving is None:
            return stay

        candidates, totals = [], []
        for candidate in observation.get("candidates", []) or []:
            cid = candidate.get("cell_id")
            if cid is None or cid == serving or not candidate.get("eligible", True):
                continue
            power = self._number(candidate.get("rsrp_dbm"))
            sinr = self._number(candidate.get("rs_sinr_db"))
            if power is None:
                continue
            candidates.append((cid, power, sinr))
            if serving_power is not None and sinr is not None:
                # T/Ps = (Pi/Ps)(1 + 1/SINRi); all ratios are linear.
                exponent = max(-60.0, min(60.0, (power-serving_power)/10.0))
                inverse = max(-60.0, min(60.0, -sinr/10.0))
                totals.append(10.0**exponent * (1.0 + 10.0**inverse))
        if not candidates:
            return stay

        estimate = None
        if self.use_inference and totals:
            total = statistics.median(totals)
            consistent = max(totals)-min(totals) <= max(0.15*total, 1e-6)
            if total > 1.0 and consistent:
                estimate = max(-60.0, min(60.0, -10.0*math.log10(total-1.0)))
        inferred = estimate is not None
        if estimate is None:
            # Signal-gap heuristic, explicitly not a measured SINR.
            estimate = (serving_power-max(c[1] for c in candidates)
                        if serving_power is not None else -60.0)
        early = estimate > self.risk_threshold_db
        if early and (not inferred or estimate > self.risk_threshold_db + RISK_BUFFER_DB):
            return stay
        min_gain = self.min_gain_db
        backlog = None
        serving_step = None
        if inferred and estimate >= OUT_OF_SYNC_DB and observation.get("has_load"):
            serving_step = self._service_bytes(estimate, observation.get("serving_cell_load"))
            backlog = self._number(observation.get("queue_backlog_bytes"))
            if (not early and serving_step is not None
                    and backlog is not None and 0 <= backlog <= serving_step):
                # Add one loss/recovery hysteresis band while current
                # service can clear the queue in a single replay step.
                min_gain += RISK_BUFFER_DB

        if early:
            if serving_step is None or backlog is None or backlog <= serving_step:
                return stay
            loads = observation.get("candidate_cell_loads")
            if not isinstance(loads, dict):
                return stay

        for event in observation.get("recent_events", []) or []:
            if event.get("event") == "ho_attempt":
                event_time = self._number(event.get("time_ms"))
                if event_time is not None:
                    self._last_request_ms = max(self._last_request_ms, event_time)
        if self.use_cooldown and now-self._last_request_ms < self.cooldown_ms:
            return stay

        options = []
        for cid, power, sinr in candidates:
            if early:
                if (sinr is None or sinr < self.target_floor_db
                        or sinr - estimate < self.min_gain_db):
                    continue
                target_step = self._service_bytes(sinr, loads.get(cid), joining=True)
                if target_step is None:
                    continue
                # Preparation serves one source step and execution has no
                # service. Judge the remaining gain over one cooldown period.
                steps = self.cooldown_ms / self._step_ms
                stay_bytes = min(backlog, serving_step * steps)
                change_bytes = min(backlog, serving_step + target_step * max(0, steps - 2))
                if change_bytes > stay_bytes:
                    options.append((change_bytes, str(cid), cid))
            elif sinr is None:
                if serving_power is not None and power-serving_power >= max(6.0, self.min_gain_db):
                    options.append((power, str(cid), cid))
            elif sinr >= self.target_floor_db and sinr-estimate >= min_gain:
                options.append((sinr, str(cid), cid))
        if not options:
            return stay
        target = max(options)[2]
        self._last_request_ms = now
        return {"action": "request_handover", "target_cell_id": target}

    def _service_bytes(self, quality, raw_load, joining=False):
        load = self._number(raw_load)
        if load is None or not 0 <= load <= 1:
            return None
        # Count all attached UEs in this estimate. Actual share is often
        # larger because only UEs with queued data compete for bandwidth.
        peers = max(1.0, LOAD_SCALE_UES * load + int(joining))
        efficiency = math.log2(1 + 10.0 ** (min(quality, 60.0) / 10.0))
        return CHANNEL_HZ * efficiency * self._step_ms / (8000 * peers)
