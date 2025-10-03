#define SHUTTER_TIME     33
#define FLASH_TIME        5
#define N_ENGAGE          2
#define N_FILMALL        10
#define TICKS_PER_FRAME   2
#define SENSOR_THRESHOLD 32
#define MAX_COAST_MS    200
#define DISCARD_OFF_N    16

/* obtained empirically through calibration */
#define BRAKE_PER_MS 14.35

#define SHUTTER1 PD2
#define SHUTTER2 PD3
#define MOTOR1   PD4
#define MOTOR2   PD5
#define FLASH    PB4
#define FILM     PC5

// TODO add motor current sensor to:
// - check for end of film (stuck motor)
// - more precisely calculate braking time
// TODO use PWM for motor out so that I can do active dynamic braking with a PID controller

// F = 16000000
// ADC_prescaler = 128
// ADC sample at every 13
// Therefore, ADC frequency is ((16000000 / 128) / 13) = 9615.384615385 Hz
// or, 104 us per ADC sample
static uint16_t ms_to_sample_count(uint16_t ms)
{
  uint32_t us = 1000 * ms;
  /* fast rounded division by 104 */
  return ((us + 52) * 20165u) >> 21;
}

#define ADC_PIN 0

static uint8_t frame_counter = 0;
static uint16_t bwd_time;

static float calibrate_avg;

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

static uint8_t adc_drop(void)
{
  if (adc_available()) {
    adc_read();
    return 1;
  }
  return 0;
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
  uint16_t discard_bwd_n = ms_to_sample_count(discard_bwd_ms);
  /* bwd for discard_bwd_n readings */
  motor_bwd();
  while (discard_bwd_n)
    if (adc_drop())
      discard_bwd_n--;
  /* turn it off and discard discard_off_n readings */
  motor_off();
  while (discard_off_n)
    if (adc_drop())
      discard_off_n--;
  /* read 1 value */
  while (!adc_available());
  return adc_read();
}

static void motor_brake(void)
{
  if (motor_direction() == MOTOR_FWD) {
    uint16_t sample_at_05 = motor_tick(5, 5);
    uint16_t sample_at_10 = motor_tick(5, 5);
    /* TODO calculate based on calibration data and bwd for more x ms */
  }

  /* turn motor off */
  motor_off();

  /* coast until back-emf < threshold */
  uint16_t coast_max_adc_ticks = ms_to_sample_count(MAX_COAST_MS);
  while (coast_max_adc_ticks) {
    if (adc_available()) {
      if (adc_read() < SENSOR_THRESHOLD)
        break;
      coast_max_adc_ticks--;
    }
  }
}

/**********************************************************************/
static void photo(void)
{
  shutter_on();
  delay(SHUTTER_TIME);
  shutter_off();
}

/**********************************************************************/
static void flash(void)
{
  flash_on();
  delay(FLASH_TIME);
  flash_off();
}

/**********************************************************************/
#define DO_NOTHING   0
#define DO_PHOTO     1
#define DO_FLASH     2
#define DO_CALIBRATE 3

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
  Serial.println(t - action_start_time);
  action_last_time = t;
}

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
  }
  action_start_time = millis();
  action_last_time = action_start_time;
  for (int8_t photo_idx = 0; photo_idx < n; photo_idx++) {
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
      cur_film = (cur_film << 1) | (film_state() ? 1 : 0);
      if ((last_film ^ cur_film) != 0xFFFF)
        continue;
      state_change++;
      last_film = cur_film;

      /* ticks_per_frame */
      if (state_change < TICKS_PER_FRAME)
        continue;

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
          uint16_t bwd_adc_ticks = ms_to_sample_count(bwd_time);
          uint32_t t0 = millis();

          /* bwd if requested */
          if (bwd_adc_ticks > 0) {
            motor_bwd();
            while (bwd_adc_ticks) {
              if (adc_drop())
                bwd_adc_ticks--;
            }
          }

          /* turn motor off and discard discard_off_n readings */
          motor_off();
          uint8_t discard_off_n = DISCARD_OFF_N;
          while (discard_off_n)
            if (adc_drop())
              discard_off_n--;

          /* read 1 value */
          while (!adc_available());
          uint16_t val = adc_read();
          if (photo_idx > 0) {
            calibrate_avg += val;
            calibrate_n++;
          }

          /* coast until sensor threshold */
          while (!adc_available() || (adc_read() > SENSOR_THRESHOLD));

          action_taken('P');
          photo();
        }
        break;
      }
      if (go_forward)
        frame_counter++;
      else
        frame_counter--;
      break;
    }
  }
  motor_off();
  if (action == DO_CALIBRATE) {
    calibrate_avg /= (float) calibrate_n;
    Serial.print("A: ");
    Serial.println(calibrate_avg);
  }
  return true;
}

void loop()
{
  while (Serial.available() > 0) {
    uint8_t c = Serial.read();
    switch (c) {
    case '+':
      Serial.println("fwd 1");
      action(+1,         DO_NOTHING, 1000);
      break;
    case '-':
      Serial.println("back 1");
      action(-1,         DO_NOTHING, 1000);
      break;

    case 'e':
      Serial.println("engaging");
      action(+N_ENGAGE,  DO_NOTHING, 2000);
      frame_counter = 0;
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

    case 'r':
      Serial.print("rewinding ");
      Serial.print(frame_counter);
      Serial.println(" frames");
      if (frame_counter > 0)
        action(-frame_counter, DO_NOTHING, 1000);
      break;

    case 'C':
      bwd_time = 0;
calibrate:
      Serial.print("calibrating ");
      Serial.println(bwd_time);
      action(+8, DO_CALIBRATE, 1000);
      break;
    case 'D':
      bwd_time = 10;
      goto calibrate;
    case 'E':
      bwd_time = 20;
      goto calibrate;
    case 'F':
      bwd_time = 25;
      goto calibrate;
    case 'G':
      bwd_time = 30;
      goto calibrate;
    case 'H':
      bwd_time = 35;
      goto calibrate;

    case 'J':
    {
      float calibrate_per_10ms;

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

      float result_per_ms = calibrate_per_10ms / 10.;
      Serial.print("probable result: ");
      Serial.println(result_per_ms);
      if (frame_counter > 0) {
        Serial.print("rewinding ");
        Serial.print(frame_counter);
        Serial.println(" frames");
        action(-frame_counter, DO_NOTHING, 1500);
      }
// probable result: -80.30
// TODO in photo():
//  - drop 4 ADCs, read 1
//  - using "probable result", calculate how long to reach half, delay for that amount
//  - drop 4 ADCs, read 1
//  - using "probable result", calculate how long to reach half, delay for that amount
//  - do this X times until error is low, and just let it coast
    }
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

void setup()
{
  gpio_setup();

  adc_setup();
  adc_start();

  Serial.begin(115200);
  Serial.println("hi");
}
