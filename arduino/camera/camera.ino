#define SHUTTER_TIME     33
#define FLASH_TIME        5
#define N_ENGAGE          4
#define N_FILMALL        70

#define SHUTTER1 2
#define SHUTTER2 3
#define MOTOR1   4
#define MOTOR2   5
#define FLASH   12
#define FILM    A5

#define SHUTTER_MASK ((1 << SHUTTER1) | (1 << SHUTTER2))
#define SHUTTER_ON   ((1 << SHUTTER1) | (0 << SHUTTER2))
#define SHUTTER_OFF  ((0 << SHUTTER1) | (0 << SHUTTER2))
#define MOTOR_MASK   ((1 << MOTOR1)   | (1 << MOTOR2))
#define MOTOR_FWD    ((1 << MOTOR1)   | (0 << MOTOR2))
#define MOTOR_BWD    ((0 << MOTOR1)   | (1 << MOTOR2))
#define MOTOR_OFF    ((0 << MOTOR1)   | (0 << MOTOR2))

#define DO_BRAKE

// TODO add motor current sensor to:
// - check for end of film (stuck motor)
// - more precisely calculate braking time
// TODO use PWM for motor out so that I can do active dynamic braking with a PID controller

#ifdef DO_BRAKE
// guessed
#define FWD_BRAKE   50
#define BWD_BRAKE   50
#define FWD_INERTIA 20
#define BWD_INERTIA 20
#else
#define FWD_BRAKE   0
#define BWD_BRAKE   0
#define FWD_INERTIA 0
#define BWD_INERTIA 0
#endif

#define ADC_PIN 0

static void adc_setup(void)
{
  /* make sure ADC is not shut down */
  PRR   &= ~(1 << PRADC);
  /* ADC pin as input */
  DDRC  &= ~(1 << ADC_PIN);
  /* switch pull-up resistor off on ADC pin */
  PORTC &= ~(1 << ADC_PIN);
  /* digital input disable on ADC pin */
  DIDR0 |=  (1 << ADC_PIN);
  /* select internal 1.1V voltage reference and mux on ADC pin */
  ADMUX  =  (1 << REFS1) | (1 << REFS0) | ADC_PIN;
  /* ADC enable, prescaler 128 */
  ADCSRA =  (1 << ADEN) | (1 << ADPS2) | (1 << ADPS1) | (1 << ADPS0);
  /* free-running mode */
  ADCSRB =  0x00;
  /* disable analog comparator */
  ACSR  |=  (1 << ACD);
}

static void adc_start(void)
{
  /* set auto trigger */
  ADCSRA |= (1 << ADATE);
  /* start free-running conversion */
  ADCSRA |= (1 << ADSC);
}

static uint8_t adc_available(void)
{
  /* check ADC interrupt flag */
  return (ADCSRA & (1 << ADIF)) != 0;
}

static uint16_t adc_read(void)
{
  /* read ADC value */
  uint16_t ret = ADCW;
  /* clear ADC interrupt flag */
  ADCSRA |= (1 << ADIF);
  return ret;
}

static void adc_stop(void)
{
  /* unset auto trigger */
  ADCSRA &= ~(1 << ADATE);
  /* wait until there are no more conversions in progress */
  while ((ADCSRA & (1 << ADSC)) != 0);
  /* clear ADC interrupt flag */
  ADCSRA |= (1 << ADIF);
}

void setup()
{
  pinMode(FLASH, OUTPUT);
  pinMode(FILM, INPUT_PULLUP);

  // Set shutter and motor pins as output
  DDRD |= SHUTTER_MASK | MOTOR_MASK;

  adc_setup();

  Serial.begin(115200);
}

/**********************************************************************/
static uint8_t cur_pd = 0;

static void motor_fwd(void)
{
  cur_pd = (cur_pd & ~MOTOR_MASK) | MOTOR_FWD;
  PORTD = cur_pd;
}

static void motor_bwd(void)
{
  cur_pd = (cur_pd & ~MOTOR_MASK) | MOTOR_BWD;
  PORTD = cur_pd;
}

static void motor_off(void)
{
  cur_pd = (cur_pd & ~MOTOR_MASK) | MOTOR_OFF;
  PORTD = cur_pd;
}

#if 0
static void motor_brake(void)
{
  uint8_t cur_motor = (cur_pd & MOTOR_MASK);
  switch (cur_motor) {
  case MOTOR_FWD:
#if FWD_BRAKE > 0
    motor_bwd();
    delay(FWD_BRAKE);
#endif
    break;
  case MOTOR_BWD:
#if BWD_BRAKE > 0
    motor_fwd();
    delay(BWD_BRAKE);
#endif
    break;
  }
  motor_off();
  switch (cur_motor) {
  case MOTOR_FWD:
#if FWD_INERTIA > 0
    delay(FWD_INERTIA);
#endif
    break;
  case MOTOR_BWD:
#if BWD_INERTIA > 0
    delay(BWD_INERTIA);
#endif
    break;
  }
}

#elif 0 // XXX

static void motor_tick(uint8_t discard_bwd_n, uint8_t discard_off_n)
{
  /* bwd for discard_bwd_n readings */
  motor_bwd();
  while ( discard_bwd_n ) {
    if (adc_available()) {
      adc_read();
      discard_bwd_n--;
    }
  }
  /* turn it off and discard discard_off_n readings */
  motor_off();
  while ( discard_off_n ) {
    if (adc_available()) {
      adc_read();
      discard_off_n--;
    }
  }
  /* read 1 value */
  while (!adc_available());
  uint16_t adc = adc_read();
  Serial.println(adc);
}

static void motor_brake(void)
{
  uint8_t cur_motor = (cur_pd & MOTOR_MASK);
  switch (cur_motor) {
  case MOTOR_FWD:
  #if 0
#if FWD_BRAKE > 0
    motor_bwd();
    delay(FWD_BRAKE);
#endif
  #else
{
  uint32_t start_time = millis();
  adc_start();

#if 0
  /* let it run 10 ms */
  Serial.println('{');
  while ( 42 ) {
    if ((millis() - start_time) > 10)
      break;
    if (adc_available()) {
      uint16_t adc = adc_read();
      Serial.println(adc);
    }
  }
  /* run it backwards for 30 ms */
  motor_bwd();
  Serial.println(0);
  while ( 42 ) {
    if ((millis() - start_time) > 80)
      break;
    if (adc_available()) {
      uint16_t adc = adc_read();
      Serial.print(adc);
      Serial.print(',');
      Serial.print('\n');
    }
  }
#else
  for (uint8_t i = 0; i < 60; i++)
    motor_tick(22, 4);
  motor_off();
#endif

  Serial.print('t');
  Serial.print(' ');
  Serial.print(millis() - start_time);
  Serial.print('\n');
  /* turn it off */
  motor_off();
#define APFELSTRUDEL 32
  uint32_t times[APFELSTRUDEL];
  uint16_t values[APFELSTRUDEL];
  for (uint8_t i = 0; i < APFELSTRUDEL; i++) {
    while (!adc_available());
    values[i] = adc_read();
    times[i] = millis();
  }
  adc_stop();
  for (uint8_t i = 0; i < APFELSTRUDEL; i++) {
    Serial.print(times[i]);
    Serial.print(' ');
    Serial.println(values[i]);
  }
  /* stop */
  Serial.println('}');
}
  #endif
    break;
  case MOTOR_BWD:
#if BWD_BRAKE > 0
    motor_fwd();
    delay(BWD_BRAKE);
#endif
    break;
  }
  cur_pd = (cur_pd & ~MOTOR_MASK) | MOTOR_OFF;
  PORTD = cur_pd;
  switch (cur_motor) {
  case MOTOR_FWD:
#if FWD_INERTIA > 0
    delay(FWD_INERTIA);
#endif
    break;
  case MOTOR_BWD:
#if BWD_INERTIA > 0
    delay(BWD_INERTIA);
#endif
    break;
  }
}
#else
static void motor_brake(void)
{
  uint8_t cur_motor = (cur_pd & MOTOR_MASK);
  if (cur_motor == MOTOR_FWD) {
    motor_bwd();
    delay(40);
  }
  motor_off();
}
#endif

static void shutter_on(void)
{
  cur_pd = (cur_pd & ~SHUTTER_MASK) | SHUTTER_ON;
  PORTD = cur_pd;
}

static void shutter_off(void)
{
  cur_pd = (cur_pd & ~SHUTTER_MASK) | SHUTTER_OFF;
  PORTD = cur_pd;
}

/**********************************************************************/
static void photo(void)
{
  shutter_on();
  delay(SHUTTER_TIME);
  shutter_off();
}

static void flash(void)
{
  digitalWrite(FLASH, HIGH);
  delay(FLASH_TIME);
  digitalWrite(FLASH, LOW);
}

/**********************************************************************/
#define DO_NOTHING 0
#define DO_PHOTO   1
#define DO_FLASH   2

static void action(int8_t n, uint8_t action, uint16_t watchdog_time)
{
  uint8_t go_forward = (n > 0);
  uint32_t start_time = millis();
  if (!go_forward)
    n = -n;
  for (int8_t i = 0; i < n; i++) {
    uint32_t watchdog_start_time = millis();
    uint8_t film0 = digitalRead(FILM);
    if (go_forward)
      motor_fwd();
    else
      motor_bwd();
    while ( 42 ) {
      uint32_t t = millis();
      uint8_t film = digitalRead(FILM);
      if ((t - watchdog_start_time) > watchdog_time) {
        motor_brake();
        Serial.print(t - start_time);
        Serial.print(' ');
        Serial.println("watchdog");
        return;
      }
      if (film != film0) {
        if        (action == DO_NOTHING) {
          // just enough to debounce
          delay(2);
        } else if (action == DO_PHOTO) {
          motor_brake();
          photo();
        } else if (action == DO_FLASH) {
          flash();
        }
        if (i < 10) {
          Serial.print(' ');
        }
        Serial.print(i);
        Serial.print(' ');
        Serial.println(t - start_time);
        break;
      }
    }
  }
  motor_off();
}

void loop()
{
  while (Serial.available() > 0) {
    uint8_t c = Serial.read();
    switch (c) {
    case '+':
      motor_fwd();
      delay(150);
      motor_brake();
      break;
    case '-':
      motor_bwd();
      delay(150);
      motor_brake();
      break;

    case 'e':
      Serial.println("engaging");
      action(+N_ENGAGE,  DO_NOTHING, 2000);
      break;
    case 'd':
      Serial.println("disengaging");
      action(-N_ENGAGE,  DO_NOTHING, 2000);
      break;

    case 'x':
      Serial.println("flash");
      action(+N_FILMALL, DO_FLASH,   1000);
      break;
    case 'p':
      Serial.println("photo");
      action(+N_FILMALL, DO_PHOTO,   1000);
      break;

    case 'b':
      Serial.println("back 1");
      action(-1,         DO_NOTHING, 1000);
      break;
    case 'r':
      Serial.println("rewind");
      action(-N_FILMALL, DO_NOTHING, 1000);
      break;

    case '0':
      shutter_off();
      Serial.println("SHUTTER OFF");
      break;
    case '1':
      shutter_on();
      Serial.println("SHUTTER ON");
      break;
    case '2':
      motor_brake();
      Serial.println("MOTOR BRAKE");
      break;
    case '3':
      motor_fwd();
      Serial.println("MOTOR FWD");
      break;
    case '4':
      motor_bwd();
      Serial.println("MOTOR BWD");
      break;
    case '5':
      flash();
      Serial.println("FLASH");
      break;
    case 's':
      // strobe
      while ( 42 )
      {
        flash();
        delay(150);
      }
      break;
    }
  }
}
