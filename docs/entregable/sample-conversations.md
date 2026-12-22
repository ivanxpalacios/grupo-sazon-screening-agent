# Sample conversations with Sazi

Five real conversations between Sazi, Grupo Sazón's screening agent for delivery drivers, and a candidate. Together they show how Sazi handles the most common situations: answers in Spanish, missing details, corrections, off-topic questions and the license requirement.

- **Model:** `gemma4:12b` running locally in Ollama, for both stages (extraction and writing).
- **How they were made:** the candidate's answers were written in advance as test cases ([`cases/`](../../cases/), combined cases A to E). Every message from Sazi was written by the agent during the run. Each conversation ran once and passed its test case on the first try; the [batch report](../../results/20261222_043242_gemma4-12b/report.md) has the details.
- **Date:** test cases run with a fixed "today", Wednesday, January 13, 2027. That is why start dates and `created_at` fall in January 2027.
- **Quick replies:** in the web chat some questions also show buttons. Here every answer is typed.

## 1. Postal code lookup and follow-up questions

The candidate gives a landmark instead of a neighborhood (colonia), so Sazi asks for the postal code, finds Del Carmen, Coyoacán in the official catalog and confirms it. They answer "yes" to the experience question without details, so Sazi asks only for the years and the places. "Next Monday" becomes a concrete date, worked out by the code.

**Sazi:** Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery Driver position. I'll ask you a few questions to create your application; it takes about 3 minutes. What's your full name?

**Candidate:** Mario López

**Sazi:** Thanks, Mario. Do you have a valid driver's license?

**Candidate:** yes

**Sazi:** Got it. Which neighborhood (colonia) and city do you live in?

**Candidate:** near Viveros

**Sazi:** Got it. What's your postal code? If you don't know it, which alcaldía do you live in?

**Candidate:** 04100

**Sazi:** Got it. Just to confirm: Del Carmen, Coyoacán?

**Candidate:** yes

**Sazi:** Got it, Mario. Are you looking for full-time, part-time, or weekends only?

**Candidate:** part-time

**Sazi:** Got it, Mario. Which shift do you prefer: morning, afternoon, evening or flexible?

**Candidate:** mornings

**Sazi:** Got it, Mario. Have you done delivery work before, and if so, for how many years and where?

**Candidate:** yes

**Sazi:** Got it, Mario. For how many years, and where?

**Candidate:** 2 years with Uber Eats

**Sazi:** Thanks, Mario. From what day could you start?

**Candidate:** next Monday

**Sazi:** Got it, from Monday, January 18. Here's your summary:  
\- Name: Mario López  
\- Driver's license: Yes  
\- Zone: Del Carmen, Coyoacán  
\- Availability: Part-time  
\- Preferred shift: Morning  
\- Delivery experience: Yes, 2 years (Uber Eats)  
\- Start date: Monday, January 18  
Is everything correct?

**Candidate:** yes

**Sazi:** Thanks, Mario! Your application has been sent. A recruiter from Grupo Sazón will contact you.

**Application saved:**

```json
{
  "application_id": "97c6eda5-10da-46ae-b370-fd8399ae32ff",
  "vacancy_id": "grupo-sazon-delivery-driver",
  "created_at": "2027-01-13T10:00:00-06:00",
  "language": "en",
  "full_name": "Mario López",
  "has_valid_license": true,
  "zone": "cdmx-coyoacan",
  "zone_raw": "04100",
  "availability": "part_time",
  "preferred_shift": "morning",
  "has_delivery_experience": true,
  "experience_years": 2.0,
  "experience_places": [
    "Uber Eats"
  ],
  "start_date": "2027-01-18"
}
```

## 2. Switch to Spanish and the license requirement

The candidate writes in Spanish, so Sazi switches to Spanish. They say they have no driver's license, the only requirement that ends the interview. Sazi confirms it before closing politely, and nothing is saved.

**Sazi:** Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery Driver position. I'll ask you a few questions to create your application; it takes about 3 minutes. What's your full name?

**Candidate:** Hola, soy Ana Ruiz

**Sazi:** Gracias, Ana. ¿Tienes licencia de conducir vigente?

**Candidate:** no

**Sazi:** Perfecto. Solo para confirmar: ¿ahora mismo no tienes una licencia de conducir vigente?

**Candidate:** no, no tengo

**Sazi:** Gracias por tu sinceridad, Ana. Para este puesto la licencia de conducir es obligatoria, así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!

**No application saved.**

## 3. Off-topic question, corrected zone and several answers in one message

The candidate asks about pay; Sazi says it doesn't have that information and goes back to the question. Sazi reads "Roma" as the colonia in Mexico City, and the candidate corrects it to Roma in Monterrey, outside the service area. The interview goes on the same. In one message they also give their availability and shift, so Sazi skips those two questions.

**Sazi:** Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery Driver position. I'll ask you a few questions to create your application; it takes about 3 minutes. What's your full name?

**Candidate:** Mario López

**Sazi:** Thanks, Mario. Do you have a valid driver's license?

**Candidate:** yes

**Sazi:** Got it. Which neighborhood (colonia) and city do you live in?

**Candidate:** how much does it pay?

**Sazi:** I don't have that information right now, but the recruiter will be able to answer that later. Going back to the previous question: which neighborhood (colonia) and city do you live in?

**Candidate:** Roma

**Sazi:** Got it. Just to confirm: Cuauhtémoc, Mexico City?

**Candidate:** no, I mean Roma in Monterrey

**Sazi:** Thanks, Mario. Just to confirm: Roma in Monterrey?

**Candidate:** yes. Also I can only work weekends, evenings

**Sazi:** Very good. Availability: weekends only. Preferred shift: evening. Have you done delivery work before, and if so, for how many years and where?

**Candidate:** yes, 4 years with Rappi and DiDi Food

**Sazi:** Got it, Mario. From what day could you start?

**Candidate:** tomorrow

**Sazi:** Got it, from Thursday, January 14. Here's your summary:  
\- Name: Mario López  
\- Driver's license: Yes  
\- Zone: Roma  
\- Availability: Weekends only  
\- Preferred shift: Evening  
\- Delivery experience: Yes, 4 years (Rappi, DiDi Food)  
\- Start date: Thursday, January 14  
Is everything correct?

**Candidate:** yes

**Sazi:** Thanks, Mario! Your application has been sent. A recruiter from Grupo Sazón will contact you.

**Application saved:**

```json
{
  "application_id": "d5e6d2f2-7707-4302-9e75-91cb02339044",
  "vacancy_id": "grupo-sazon-delivery-driver",
  "created_at": "2027-01-13T10:00:00-06:00",
  "language": "en",
  "full_name": "Mario López",
  "has_valid_license": true,
  "zone": "out_of_service_area",
  "zone_raw": "no, I mean Roma in Monterrey",
  "availability": "weekends_only",
  "preferred_shift": "evening",
  "has_delivery_experience": true,
  "experience_years": 4.0,
  "experience_places": [
    "Rappi",
    "DiDi Food"
  ],
  "start_date": "2027-01-14"
}
```

## 4. Spanish, a first name only and a start date with no date

The candidate writes in Spanish from the start. They give only their first name, so Sazi asks for the last name. They answer the start question with «cuando me desocupe» ("whenever I get free"), which has no date, so Sazi asks again.

**Sazi:** Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery Driver position. I'll ask you a few questions to create your application; it takes about 3 minutes. What's your full name?

**Candidate:** Hola, me llamo Lucía

**Sazi:** Perfecto, Lucía. ¿Cuál es tu apellido?

**Candidate:** Hernández

**Sazi:** Gracias, Lucía. ¿Tienes licencia de conducir vigente?

**Candidate:** sí

**Sazi:** Muy bien. ¿En qué colonia y ciudad vives?

**Candidate:** Vivo en Tlalpan, CDMX

**Sazi:** Perfecto. Solo para confirmar: ¿Tlalpan, Ciudad de México?

**Candidate:** sí

**Sazi:** Muy bien. ¿Buscas tiempo completo, medio tiempo o solo fines de semana?

**Candidate:** medio tiempo

**Sazi:** Gracias, Lucía. ¿Qué turno prefieres: mañana, tarde, noche o flexible?

**Candidate:** en la tarde

**Sazi:** Perfecto. ¿Has trabajado antes en reparto? Si es así, ¿cuántos años y dónde?

**Candidate:** sí, 3 años en DiDi Food

**Sazi:** Muy bien. ¿Desde qué día podrías empezar?

**Candidate:** cuando me desocupe

**Sazi:** Entiendo. Te lo pregunto de otra forma: ¿qué fecha específica podrías empezar a trabajar con nosotros?

**Candidate:** el próximo lunes

**Sazi:** Perfecto, a partir del lunes 18 de enero. Este es el resumen:  
\- Nombre: Lucía Hernández  
\- Licencia de conducir: Sí  
\- Zona: Tlalpan, Ciudad de México  
\- Disponibilidad: Medio tiempo  
\- Turno de preferencia: Tarde  
\- Experiencia en reparto: Sí, 3 años (DiDi Food)  
\- Fecha de inicio: lunes 18 de enero  
¿Está todo correcto?

**Candidate:** sí

**Sazi:** ¡Gracias, Lucía! Tu solicitud fue enviada. Una persona del equipo de reclutamiento de Grupo Sazón se pondrá en contacto contigo.

**Application saved:**

```json
{
  "application_id": "26d2d1b7-c9db-4940-a818-71ff3a61ffad",
  "vacancy_id": "grupo-sazon-delivery-driver",
  "created_at": "2027-01-13T10:00:00-06:00",
  "language": "es",
  "full_name": "Lucía Hernández",
  "has_valid_license": true,
  "zone": "cdmx-tlalpan",
  "zone_raw": "Vivo en Tlalpan, CDMX",
  "availability": "part_time",
  "preferred_shift": "afternoon",
  "has_delivery_experience": true,
  "experience_years": 3.0,
  "experience_places": [
    "DiDi Food"
  ],
  "start_date": "2027-01-18"
}
```

## 5. Correcting the license answer and the summary

The candidate first says they have no license and corrects it to yes when Sazi asks to confirm, so the interview goes on. At the summary they say "no" without saying what is wrong; Sazi asks which detail to change, updates the shift and shows the summary again before saving.

**Sazi:** Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery Driver position. I'll ask you a few questions to create your application; it takes about 3 minutes. What's your full name?

**Candidate:** Carlos Méndez

**Sazi:** Thanks, Carlos. Do you have a valid driver's license?

**Candidate:** no

**Sazi:** Got it. Just to confirm: you don't have a valid driver's license right now?

**Candidate:** sorry, I misread. Yes, I do have a valid license

**Sazi:** Thanks, Carlos. Which neighborhood (colonia) and city do you live in?

**Candidate:** I live in Iztapalapa

**Sazi:** Got it. Just to confirm: Iztapalapa, Mexico City?

**Candidate:** yes

**Sazi:** Got it. Are you looking for full-time, part-time, or weekends only?

**Candidate:** weekends only

**Sazi:** Got it, Carlos. Which shift do you prefer: morning, afternoon, evening or flexible?

**Candidate:** evenings

**Sazi:** Got it, Carlos. Have you done delivery work before, and if so, for how many years and where?

**Candidate:** no, this would be my first delivery job

**Sazi:** Got it, Carlos. From what day could you start?

**Candidate:** tomorrow

**Sazi:** Got it, from Thursday, January 14. Here's your summary:  
\- Name: Carlos Méndez  
\- Driver's license: Yes  
\- Zone: Iztapalapa, Mexico City  
\- Availability: Weekends only  
\- Preferred shift: Evening  
\- Delivery experience: No  
\- Start date: Thursday, January 14  
Is everything correct?

**Candidate:** no

**Sazi:** Got it, Carlos. Which detail would you like to change?

**Candidate:** the shift, I'd rather work mornings

**Sazi:** Here's your summary:  
\- Name: Carlos Méndez  
\- Driver's license: Yes  
\- Zone: Iztapalapa, Mexico City  
\- Availability: Weekends only  
\- Preferred shift: Morning  
\- Delivery experience: No  
\- Start date: Thursday, January 14  
Is everything correct?

**Candidate:** yes

**Sazi:** Thanks, Carlos! Your application has been sent. A recruiter from Grupo Sazón will contact you.

**Application saved:**

```json
{
  "application_id": "9689d6fa-4683-4e4d-b72f-3b1e4325e2e7",
  "vacancy_id": "grupo-sazon-delivery-driver",
  "created_at": "2027-01-13T10:00:00-06:00",
  "language": "en",
  "full_name": "Carlos Méndez",
  "has_valid_license": true,
  "zone": "cdmx-iztapalapa",
  "zone_raw": "I live in Iztapalapa",
  "availability": "weekends_only",
  "preferred_shift": "morning",
  "has_delivery_experience": false,
  "experience_years": null,
  "experience_places": null,
  "start_date": "2027-01-14"
}
```
