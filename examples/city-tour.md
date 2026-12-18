---
format: tentadown
title: City tour
lang: en-US
total-points: 25
---

# Finding your way

## Instructions {#instructions .document}

You arrive by train and have an afternoon to explore the city.
North is at the top of the map. The map is not drawn to scale.

![City centre with four buildings around a crossroads](figures/city-map.png){width=600px}

Use the marked crossings when planning your route. You may use a calculator.

## Before you start {#rules .acknowledgement}

[I have read the instructions.]{.confirm}

Continue to the map question.

## City map {#map .multiple-choice points="2"}

![Museum northwest, library northeast, station southwest, town hall southeast](figures/city-map.png){.main width=600px}

North is at the top. Which building is directly north of the railway station?

- [ ] The library
- [x] The museum
- [ ] The town hall

## Giving directions {#directions .short-text points="3" input-height="5"}

![Crossings on all four sides. Museum northwest, library northeast, station southwest, town hall southeast.](figures/city-map.png){.main width=600px}

Describe two ways to get from the railway station to the library using
the marked crossings. Name the building you pass on each route.

{{answer}}

Use one sentence per route.

```author-only
One route goes north past the museum, then east to the library.
The other goes east past the town hall, then north to the library.
```

# Getting around

## Walking time {#walking .numeric points="2" answer="30" tolerance="0.1" input-width="5"}

You walk 2 km along the river at a constant speed of 4 km/h.
Use distance $d$ and speed $v$ to find the time in hours, then convert to minutes.

$$t = \frac{d}{v}$$

The walk takes {{answer}} minutes.

## Speed units {#units .text-entry points="2" answers="kilometres per hour|kilometers per hour"}

A road sign gives a speed limit of 30 km/h. Write the unit km/h in full.
{{answer}}

## Taxi fare {#taxi .true-false points="2" answer="true"}

A taxi fare in euros is given by $C = 5 + 2d$, where $d$ is the distance
in kilometres. A 3 km ride costs 11 euros.

## Travel time {#travel .multiple-response points="4" scoring="per-true" wrong="-1" max-selections="2"}

Which journeys take exactly 30 minutes at a constant speed?

- [x] Walking 3 km at 6 km/h
- [ ] Cycling 6 km at 15 km/h
- [x] Driving 25 km at 50 km/h

## A car-free street {#street .essay points="6" input-height="20"}

The city is considering closing the street between the station and
the museum to cars on Saturdays.

| Group | Request |
| --- | --- |
| Museum visitors | More space for people waiting outside |
| Taxi drivers | A place to pick up passengers near the station |

Should the city try the closure? Explain how it would affect each
group and suggest one way to address a drawback of your proposal.

## Fare calculator {#fare .code points="4"}

Write a Python function `fare(km)` that returns the cost of a taxi ride
in euros. The starting fare is 5 euros. Each kilometre adds 2 euros.
Allow fractional distances, such as 1.5 km.
