/* camera constants */
#define TICKS_PER_FRAME   2
#define BRAKE_PER_MS     36

#if 0
// NOTE using 20W USB-C UGREEN power supply

// Olympus Trip 301
#define BRAKE_PER_MS 30
// SENSOR 0: 3000
// SENSOR 1: 1000
// FULL-FRAME
#define INITIAL_GUESSTIMATE 440
// ^^ first few frames with x (flash)

// Canon Prima BF-800
#define BRAKE_PER_MS 28
// SENSOR 0: 1300
// SENSOR 1: 3300
// FULL-FRAME
#define INITIAL_GUESSTIMATE 500
// ^^ first few frames with x (flash)

// Canon Prima BF-80
#define BRAKE_PER_MS 30
// SENSOR 0: 1400
// SENSOR 1: 1200
// HALF-FRAME
#define INITIAL_GUESSTIMATE 280
// ^^ first few frames with x (flash)

#endif

/* hardware pins */
#define SHUTTER1 PD5
#define SHUTTER2 PD4
#define MOTOR1   PD2
#define MOTOR2   PD3
#define FLASH    PB4
#define FILM     PC5
#define ADC_PIN  PC0

/* config */
#define SHUTTER_TIME                   33
#define FLASH_TIME                      5
#define N_ENGAGE                        2
#define N_FILMALL                      10
#define SENSOR_THRESHOLD               32
#define DISCARD_OFF_N                   5
#define BRAKE_TIME_INIT                 5
#define BRAKE_PERCENTAGE_PER_ITERATION 50
#define BWD_BRAKE_TIME                 30
#define REWIND_TIMEOUT_MS            5000

static constexpr uint8_t brake_factor_per_ms = (100 * BRAKE_PER_MS) / BRAKE_PERCENTAGE_PER_ITERATION;

// TODO:
// - check for end of film (stuck motor)

// F = 16000000
// ADC_prescaler = 128
// ADC sample at every 13
// Therefore, ADC frequency is ((16000000 / 128) / 13) = 9615.384615385 Hz
// or, 104 us per ADC sample
static uint16_t ms_to_sample_count(uint16_t ms)
{
  uint32_t us = 1000 * (uint32_t) ms;
  /* fast rounded division by 104 */
  return ((us + 52) * 20165u) >> 21;
}

static uint8_t frame_counter = 0;
static uint16_t bwd_time;
static uint8_t last_brake_count = 0;
static uint8_t last_brake_time = 0;

/******************************** ADC *********************************/

static void adc_setup(void)
{
  /* make sure ADC is not shut down */
  PRR    &= ~(1 << PRADC);
  /* ADC pin as input */
  DDRC   &= ~(1 << ADC_PIN);
  /* switch pull-up resistor off on ADC pin */
  PORTC  &= ~(1 << ADC_PIN);
  /* digital input disable on ADC pin */
  DIDR0  |=  (1 << ADC_PIN);
  /* select internal 1.1V voltage reference and mux on ADC pin */
  ADMUX   =  (1 << REFS1) | (1 << REFS0) | ADC_PIN;
  /* ADC enable, prescaler 128 */
  ADCSRA  =  (1 << ADEN) | (1 << ADPS2) | (1 << ADPS1) | (1 << ADPS0);
  /* free-running mode */
  ADCSRB  =  0x00;
  /* disable analog comparator */
  ACSR   |=  (1 << ACD);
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

static void adc_delay_n(uint16_t discard_n)
{
  while (discard_n) {
    if (adc_available()) {
      adc_read();
      discard_n--;
    }
  }
}

static void adc_delay_ms(uint16_t discard_ms)
{
  uint16_t discard_n = ms_to_sample_count(discard_ms);
  adc_delay_n(discard_n);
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

/******************************** GPIO ********************************/

#define SHUTTER_MASK ((1 << SHUTTER1) | (1 << SHUTTER2))
#define SHUTTER_ON   ((1 << SHUTTER1) | (0 << SHUTTER2))
#define SHUTTER_OFF  ((0 << SHUTTER1) | (0 << SHUTTER2))
#define MOTOR_MASK   ((1 << MOTOR1)   | (1 << MOTOR2))
#define MOTOR_FWD    ((1 << MOTOR1)   | (0 << MOTOR2))
#define MOTOR_BWD    ((0 << MOTOR1)   | (1 << MOTOR2))
#define MOTOR_OFF    ((0 << MOTOR1)   | (0 << MOTOR2))
#define FLASH_MASK    (1 << FLASH)
#define FILM_MASK     (1 << FILM)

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

static uint8_t motor_direction(void)
{
  return (cur_pd & MOTOR_MASK);
}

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

static uint8_t film_state(void)
{
  return PINC & FILM_MASK;
}

static void flash_on(void)
{
  PORTB |= FLASH_MASK;
}

static void flash_off(void)
{
  PORTB &= ~FLASH_MASK;
}

static void gpio_setup(void)
{
  /* Set flash pin as output */
  PORTB &= ~(1 << FLASH);
  DDRB  |=  (1 << FLASH);

  /* Set film sensor as input with internal pull-up */
  DDRC  &= ~(1 << FILM);
  PORTC |=  (1 << FILM);

  /* Set shutter and motor pins as output */
  PORTD &= ~(SHUTTER_MASK | MOTOR_MASK);
  DDRD  |=  (SHUTTER_MASK | MOTOR_MASK);
}

/**********************************************************************/
static uint16_t motor_tick(uint8_t discard_bwd_ms, uint8_t discard_off_n)
{
  /* bwd for discard_bwd_n readings */
  if (discard_bwd_ms > 0) {
    motor_bwd();
    adc_delay_ms(discard_bwd_ms);
  }
  /* turn it off and discard discard_off_n readings */
  motor_off();
  adc_delay_n(discard_off_n);
  /* read 1 value */
  while (!adc_available());
  return adc_read();
}

static void motor_coast(void)
{
  while (!adc_available() || (adc_read() > SENSOR_THRESHOLD));
}

static void motor_brake(void)
{
  uint8_t dir = motor_direction();
  if (dir == MOTOR_BWD) {
    /* brake for a while, open loop, no worries... */
    motor_fwd();
    _delay_ms(BWD_BRAKE_TIME);
    /* turn motor off */
    motor_off();
  } else if (dir == MOTOR_FWD) {
    uint32_t t = millis();
    uint16_t last_sample = motor_tick(BRAKE_TIME_INIT, DISCARD_OFF_N);
    while (last_sample > SENSOR_THRESHOLD) {
      last_brake_count++;
      bwd_time = last_sample / brake_factor_per_ms;
      last_sample = motor_tick(bwd_time, DISCARD_OFF_N);
    }
    last_brake_time = millis() - t;
  }
}

/**********************************************************************/
static void photo(void)
{
  shutter_on();
  _delay_ms(SHUTTER_TIME);
  shutter_off();
}

/**********************************************************************/
static void flash(void)
{
  flash_on();
  _delay_ms(FLASH_TIME);
  flash_off();
}

/**********************************************************************/
#define DO_NOTHING   0
#define DO_PHOTO     1
#define DO_FLASH     2
#define DO_CALIBRATE 3
#define DO_SENSOR    4

static uint32_t action_start_time;
static uint32_t action_last_time;
static void action_taken(char c)
{
  static uint32_t last_t = 0;
  uint32_t t = millis();
  Serial.print(c);
  Serial.print(' ');
  if (frame_counter < 10) {
    Serial.print(' ');
  }
  Serial.print(frame_counter);
  Serial.print(' ');
  Serial.print(t - action_last_time);
  Serial.print(' ');
  if (last_brake_time != 0) {
    Serial.print('[');
    Serial.print('b');
    Serial.print(last_brake_count);
    Serial.print(' ');
    Serial.print(last_brake_time);
    Serial.print(']');
    Serial.print(' ');
    last_brake_count = 0;
    last_brake_time = 0;
  }
  Serial.println(t - action_start_time);
  action_last_time = t;
}

#define SENSOR_READINGS 6
static uint16_t sensor_count[SENSOR_READINGS][2];

static float calibrate_avg;
static bool action(int8_t n, uint8_t action, uint16_t watchdog_time)
{
  uint16_t last_film = film_state() ? 0xFFFF : 0x0000;
  uint16_t cur_film = ~last_film;
  uint8_t calibrate_n;
  uint8_t go_forward = (n > 0);
  if (!go_forward)
    n = -n;
  if (action == DO_CALIBRATE) {
    calibrate_avg = 0;
    calibrate_n = 0;
  } else if (action == DO_SENSOR) {
    for (uint8_t i = 0; i < SENSOR_READINGS; i++) {
      sensor_count[i][0] = 0;
      sensor_count[i][1] = 0;
    }
  }
  action_start_time = millis();
  action_last_time = action_start_time;
  for (int8_t action_idx = 0; action_idx < n; action_idx++) {
    uint32_t watchdog_start_time = millis();
    uint8_t state_change = 0;
    if (go_forward) {
      motor_fwd();
    } else {
      motor_bwd();
    }
    while ( 42 ) {
      uint32_t t = millis();
      /* watchdog */
      if ((t - watchdog_start_time) >= watchdog_time) {
        motor_brake();
        Serial.print(t - action_start_time);
        Serial.print(' ');
        Serial.println("watchdog");
        return false;
      }

      /* debounce state change using adc ticks (16 different in a row) */
      while (!adc_available());
      adc_read();
      uint8_t cur_state = film_state() ? 1 : 0;
      if (action == DO_SENSOR)
        sensor_count[action_idx][cur_state]++;
      cur_film = (cur_film << 1) | cur_state;
      if ((last_film ^ cur_film) != 0xFFFF)
        continue;
      state_change++;
      last_film = cur_film;

      /* ticks_per_frame */
      if (state_change < TICKS_PER_FRAME)
        continue;

      /* increase/decrease frame_counter */
      if (go_forward)
        frame_counter++;
      else
        frame_counter--;

      /* perform action */
      switch (action) {
      case DO_NOTHING:
        action_taken('N');
        break;
      case DO_PHOTO:
        motor_brake();
        action_taken('P');
        photo();
        break;
      case DO_FLASH:
        action_taken('F');
        flash();
        break;
      case DO_CALIBRATE:
        {
          uint16_t val = motor_tick(bwd_time, DISCARD_OFF_N);
          if (action_idx > 0) {
            calibrate_avg += val;
            calibrate_n++;
          }

          /* coast until sensor threshold */
          motor_coast();

          action_taken('P');
          photo();
        }
        break;
      case DO_SENSOR:
        // nothing, not even Serial.print()
        break;
      }
      break;
    }
  }
  motor_off();
  if (action == DO_CALIBRATE) {
    calibrate_avg /= (float) calibrate_n;
    Serial.print("A: ");
    Serial.println(calibrate_avg);
  } else if (action == DO_SENSOR) {
    for (uint8_t i = 0; i < SENSOR_READINGS; i++) {
      Serial.print(" 0: ");
      Serial.print(sensor_count[i][0]);
      Serial.print(" 1: ");
      Serial.println(sensor_count[i][1]);
    }
  }
  return true;
}

/**********************************************************************/

void loop()
{
  float calibrate_per_10ms;
  while (Serial.available() > 0) {
    uint8_t c = Serial.read();
    switch (c) {

    /* engage */
    case 'e':
      Serial.println("engaging");
      action(+N_ENGAGE,  DO_NOTHING, 2000);
      frame_counter = 0;
      break;

    /* disengage */
    case 'd':
      Serial.println("disengaging");
      action(-N_ENGAGE,  DO_NOTHING, 2000);
      break;

    /* read film sensor */
    case 'S':
      Serial.println("film sensor");
      action(+SENSOR_READINGS, DO_SENSOR, 2000);
      break;

    /* calibrate */
    case 'C':
      /* informative */
      Serial.println("calibrating 0");
      bwd_time = 0;
      if (!action(+4, DO_CALIBRATE, 1000))
        break;

      /* gather data at 5 */
      Serial.println("calibrating 5");
      bwd_time = 5;
      if (!action(+9, DO_CALIBRATE, 1000))
        break;
      calibrate_per_10ms = calibrate_avg;

      /* gather data at 15 */
      Serial.println("calibrating 15");
      bwd_time = 15;
      if (!action(+9, DO_CALIBRATE, 1000))
        break;
      calibrate_per_10ms -= calibrate_avg;

      Serial.print("brake_per_ms: ");
      Serial.println(calibrate_per_10ms / 10.);

      goto rewind;

    /* take N_FILMALL photos */
    case 'p':
      Serial.println("photo");
      action(+N_FILMALL, DO_PHOTO,   1000);
      break;

    /* take N_FILMALL flashes */
    case 'x':
      Serial.println("flash");
      shutter_on();
      action(+N_FILMALL, DO_FLASH,   1000);
      shutter_off();
      break;

    /* rewind */
    case 'r':
rewind:
      Serial.print("rewinding ");
      Serial.print(frame_counter);
      Serial.println(" frames");
      if (frame_counter > 0)
        action(-frame_counter, DO_NOTHING, REWIND_TIMEOUT_MS);
      break;

    /* forward 1 */
    case '+':
      Serial.println("fwd 1");
      action(+1,         DO_NOTHING, 1000);
      break;

    /* rewind 1 */
    case '-':
      Serial.println("back 1");
      action(-1,         DO_NOTHING, 1000);
      break;

    /* debug */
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
    }
  }
}

void setup()
{
  gpio_setup();

  adc_setup();
  adc_start();

  Serial.begin(115200);
  Serial.println("hi");
}
