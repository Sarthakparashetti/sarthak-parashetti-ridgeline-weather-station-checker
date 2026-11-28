# DECISIONS

## 01. Which station would the tech prefer to go to and what would they look for?

Go to a community garden such as S04 – Foothills Community Garden.

The primary worry is the possibility that the sensor may be biased due to direct sunlight after the maintenance and repainting activities, which occurred on 15 March.

It varies slightly from neighbouring stations, with temperatures about 2-3℃ higher when the sun is shining, and about 5℃ higher in April. But, overnight readings are close to neighbouring stations.

This implies that the difference may be due to solar heating of the temperature sensor or its mounting instead of an increase in ambient temperature.

Before installing the radiation shield, the technician should check the radiation shield, mounting position of the temperature sensor, and the temperature sensor post that has been recently painted. They should then set a calibrated reference thermometer in a shaded spot next to the sensor and note both the temperature readings in the middle of the day.

If the difference is seen consistently in the direction of the positive, the mounting arrangement or the radiation shield should be changed and retested.

**Why not S03?**

Another station that has major temperature issues is S03. It has four readings outside of the wide temperature range (-40°C and +85°C) and about 80 hours of the same reading at 6.5°C.

But it is easier to detect these problems in the collated data, and the bad readings may be identified and ignored in analysis.

S04 is a higher priority for physical inspection since there is not quite as easy a temperature bias. Unless detected it may lead to a systematic error in the temperature analysis and spring averages of the network.

Data corrections and/or exclusions may be used to resolve issues at S02, S06 and S07, subject to verification.

---

## 02. What is the most questionable decision that I made in the CSV?

My least confident correction is the one I've made for S04, a proposed temperature correction.

It is suggested that the recorded temperature be reduced by about 0.005°C per global horizontal irradiance (GHI) W/m2.

In this case, it would be around 5°C for a GHI of 1,000 W/m².

There is evidence supporting this decision:

- S04 more closely agrees with the neighbouring stations at night.
- When there is strong sunlight it will increase the temperature difference.
The unusual behaviour occurs following the maintenance/repainting work recorded on 15 March.
The difference in temperature increases in April.

There are some limitations, however:

The reference temperature is assumed based on other stations at different elevations in the vicinity.
The difference in elevations is assumed to be +6.5°C/ km.
The strength of the temperature difference is different for periods of observation.
The exact cause of the heating has not been substantiated by an on-site inspection.

Hence I would not consider this correction a calibration, but rather a provisional estimation.

How would I make myself more confident?

A calibrated thermometer should be set up in the shade next to the S04 sensor in the middle of the day, and the results compared under varying sunlight conditions.

This would help to identify if the difference is a result of the solar heating of the sensor and/or local temperature differences.

---

## 03. Where did an AI tool give me false information and what was my way of finding it?

I have seen some instances where the AI-driven method gave me inaccurate results, during the analysis process. I compared these results with the raw station data, as well as the maintenance records and GPS information.

Three examples were of special significance.

### A. Wind-speed analysis

The first detection approach was to detect the largest change in a smoothed wind-speed ratio. It reported a change of S07 on 16 March but it was actually the date of the actual maintenance of the change, which was around 26 March. It also wrongly marked S01 and S04.

The issue was identified as a problem because the results were not in sync with the maintenance notebook.

I looked at the hourly ratios for wind speed, and compared these with maintenance records. I then applied a "least-squares level-shift" to pinpoint the more regular change at S07.

This prevented the consideration of normal variations at other stations as sensor replacement problems.

B. Analysis of the atmosphere at the Earth's surface.

The first one was to use an exponential reduction of sea level pressure. This added artificial variation of ~±5 hPa at S01, causing a faulty appearance to this station.

I compared to the original pressure readings and worked out the differences between the pressures every 10 minutes. The changes I then compared with the changes at neighbouring stations.

This indicated that the problem of S01 was not due to a fault in the sensor, but primarily due to the pressure reduction method.

Rather a pressure jump was noted, of about 6.5 hPa at S02, which corresponds with the maintenance record on the pressure-board replacement.

Create copies of the timestamps at S06.Create copies of the timestamps at S06.

There were 36 groups of repeated timestamps in S06.

First, the idea of a standard duplicate-removal operation appeared a simple solution. When checking the records, however, it was found that the repeated timestamps had different measurements.

It was a six hour logger clock offset that occurred following the battery replacement.

It would be impossible to delete the duplicates without losing potentially useful observations.

I checked the NMEA GPS RMC timestamps with the logger's and found that there was a consistent six hour difference.

It was proper to adjust the faulty timings by GPS evidence, and to look into each record of the conflict separately.

The duplicate records at S08, however, were exact copies; it was appropriate to keep one copy of each repeated record.

The examples illustrated just how important it is to always cross check outputs from AI with original data and supporting evidence.

---

## 04. What would be the dimensions of this checker in 500 stations next year?

If I expanded the weather network from 8 stations to 500, I would enhance the checker by doing the following things.

### 1. Automate data ingestion

I would have an automated procedure that would download new station data from a central source and check the format of the downloaded file before using it for analysis.

### 2. Utilize historical station base levels specific to the station.

There may be variations in temperature, humidity and wind speed at some stations.

For this reason, I would maintain historical baselines for individual stations and not rely solely on fixed thresholds.

This would help shed light on whether unusual weather or sensor issues are causing the fluctuations.

### 3. Prioritise detected flags

I would rank detected problems based on:

- Number of readings affected.
- Number of days the issue persists.
- The extent or degree of abnormal measurements.
- Impact on important weather calculations.
- Maintenance reports and GPS data to support.

This would enable coordinator to prioritise the most critical ones initially.

### 4. Generate weekly summaries

The system could process hundreds of CSV files automatically, and create a weekly network health report with the most critical station issues and actionable items.

What would I take out or make easier?

I would minimise the details of reporting individual GPS sentence problems if they don't impact the final station timestamps. I would also try to not have extraneous informational flags in the main coordinator report.

What would I never fully program?

I would not let the system delete observations or apply uncertain sensor corrections without human review, as there are risks that the observations may be lost.Would not permit permanent deletion of observations or application of uncertain sensor corrections without human review, because there is risk of losing observations.

Likewise, dispatching technicians to stations should be left in the hands of humans as it is a running expense and physical checkup.

The system should give evidence and suggestions, and the coordinator will decide.

---

## 05. On 20 March 2025, at what time is the sun at its highest point in the sky above S04?

The approximate longitude of S04 is **105.146° W**.

Earth rotates 15° every hour. Thus, the longitude is equal to:

105.146 / 15 = 7.0097 hours

This equals some 7 hours and 35 seconds.

Because S04 is west of the Greenwich meridian, here the local mean solar noon is later than UTC:

12:00:00 + 07:00:35 = 19:00:35 UTC

But, apparent solar time is not the same as mean solar time due to the equation of time effect.

The equation of time will be about -7.5 minutes on 20 March 2025. This results in apparent solar time being ahead of mean solar time; that is, apparent solar noon is about 7.5 minutes early.

Therefore:

19:00:35 + 00:07:30 = 19:08:05 UTC

**Final approximate answer: 19:08 UTC on 20 March 2025.**

This calculation can be helpful for the station timing test.

The time when the sun is at its highest elevation should be approximately when this is calculated. The maximum GHI recorded may not happen at the same time, however, since clouds/climate can impact the incoming solar radiation.

This distinction can be helpful to investigate station clock issues especially the six hour GPS/logger offset encountered at S06.