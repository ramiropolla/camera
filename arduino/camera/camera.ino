#define SHUTTER_TIME     33
#define FLASH_TIME        5
#define N_ENGAGE          2
#define N_FILMALL        10
#define TICKS_PER_FRAME   2
#define DEBOUNCE_MS       2
#define SENSOR_THRESHOLD 32
#define MAX_COAST_MS    200
#define LLS_START         8
#define MAX_LLS_COUNT    32
#define LLS_SENSOR_THRESHOLD 8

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
#if 0
  return (us + 52) / 104;
#else
  /* fast division by 104 */
  return ((us + 52) * 20165u) >> 21;
#endif
}

#define ADC_PIN 0

static uint8_t frame_counter = 0;
static uint16_t bwd_time;
static uint16_t lls_time;

static float calibrate_a_avg;
static float calibrate_b_avg;
static float brake_per_ms;

/******************************** LLS *********************************/

typedef struct lls_t {
  uint16_t n;
  uint32_t sum_x;
  uint32_t sum_y;
  uint32_t sum_xy;
  uint32_t sum_xx;
} lls_t;

static lls_t lls_cur;

static void lls_reset(void)
{
  lls_cur.n      = 0;
  lls_cur.sum_x  = 0;
  lls_cur.sum_y  = 0;
  lls_cur.sum_xy = 0;
  lls_cur.sum_xx = 0;
}

static void lls_add(uint32_t x, uint32_t y)
{
  lls_cur.n      += 1;
  lls_cur.sum_x  += x;
  lls_cur.sum_y  += y;
  lls_cur.sum_xy += x * y;
  lls_cur.sum_xx += x * x;
}

static lls_t lls_saved[MAX_LLS_COUNT];
static uint8_t lls_saved_count;

static void lls_reset_saved(void)
{
  lls_saved_count = 0;
}

static void lls_save(void)
{
  lls_saved[lls_saved_count++] = lls_cur;
}

static void lls_final(uint16_t idx, float *pa, float *pb)
{
  uint16_t n     = lls_saved[idx].n;
  float f_sum_x  = lls_saved[idx].sum_x;
  float f_sum_y  = lls_saved[idx].sum_y;
  float f_sum_xy = lls_saved[idx].sum_xy;
  float f_sum_xx = lls_saved[idx].sum_xx;
  float b = ((n * f_sum_xy) - (f_sum_x * f_sum_y))
          / ((n * f_sum_xx) - (f_sum_x * f_sum_x));
  float a = (f_sum_y - (b * f_sum_x))
          / n;
  *pa = a;
  *pb = b;
}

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

static void debounce(void)
{
  delay(DEBOUNCE_MS);
}

#if 0
static void lls(float *pa, float *pb)
{
  uint16_t n = 0;
  uint32_t sum_x  = 0;
  uint32_t sum_y  = 0;
  uint32_t sum_xy = 0;
  uint32_t sum_xx = 0;
  for (uint16_t i = 16; i < ADC_COUNT; i++) {
    uint16_t y16 = adc_values[i];
    if (y16 < 100)
      break;
    n++;
    uint32_t x = i;
    uint32_t y = y16;
    sum_x  += x;
    sum_y  += y;
    sum_xy += x * y;
    sum_xx += x * x;
  }
  float f_sum_x  = sum_x;
  float f_sum_y  = sum_y;
  float f_sum_xy = sum_xy;
  float f_sum_xx = sum_xx;
  float b = ((n * f_sum_xy) - (f_sum_x * f_sum_y))
          / ((n * f_sum_xx) - (f_sum_x * f_sum_x));
  float a = (f_sum_y - (b * f_sum_x))
          / n;
  Serial.print(a);
  if (b < 0) {
    Serial.print(" - ");
    Serial.print(-b);
  } else {
    Serial.print(" + ");
    Serial.print(b);
  }
  Serial.println("*x");
  *pa = a;
  *pb = b;
}
#endif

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
#if 0
  uint8_t last_film = film_state();
#else
  uint16_t last_film = film_state() ? 0xFFFF : 0x0000;
  uint16_t cur_film = 0;
#endif
  uint8_t calibrate_n;
  uint8_t go_forward = (n > 0);
  if (!go_forward)
    n = -n;
  if (action == DO_CALIBRATE) {
    calibrate_a_avg = 0;
    calibrate_b_avg = 0;
    calibrate_n = 0;
  }
  action_start_time = millis();
  action_last_time = action_start_time;
  uint32_t last_state_change = action_start_time;
  for (int8_t i = 0; i < n; i++) {
    uint32_t watchdog_start_time = millis();
    uint32_t debounce_start_time;
    bool debounce_ing = false;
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
      /* debounce state change */
#if 0
      uint8_t film = film_state();
      if (film == last_film) {
        /* debounce failed. reset */
        debounce_ing = false;
        continue;
      } else {
        if (!debounce_ing) {
          /* start debounce */
          debounce_start_time = t;
          debounce_ing = true;
#ifdef DEBUG_STATE_CHANGE
          Serial.print('~');
#endif
          continue;
        } else {
          if ((t - debounce_start_time) < DEBOUNCE_MS) {
            /* keep waiting for state change end */
            continue;
          } else {
#ifdef DEBUG_STATE_CHANGE
            if (state_change == 0) {
              Serial.print('[');
              Serial.print(' ');
            }
            Serial.print(film);
            Serial.print(' ');
            Serial.print(t - last_state_change);
            Serial.print(' ');
#endif
            state_change++;
            last_state_change = t;
            last_film = film;
            /* break out */
          }
        }
      }
#else
      /* wait for 1 ADC sample (104 us) */
      while (!adc_available());
      cur_film = (cur_film << 1) | (film_state() ? 1 : 0);
      if ((last_film ^ cur_film) != 0xFFFF)
        continue;
      state_change++;
#endif
      /* ticks_per_frame */
      if (state_change < TICKS_PER_FRAME)
        continue;
#ifdef DEBUG_STATE_CHANGE
      Serial.println(']');
#endif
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
          uint16_t lls_adc_ticks = ms_to_sample_count(lls_time);
          uint32_t t0 = millis();

          /* bwd if requested */
          if (bwd_adc_ticks > 0) {
            motor_bwd();
            while (bwd_adc_ticks) {
              if (adc_drop())
                bwd_adc_ticks--;
            }
          }

          /* turn motor off */
          motor_off();

          /* collect data for lls */
          lls_reset_saved();
          bool keep_going = true;
          for (uint8_t j = 0; keep_going && j < MAX_LLS_COUNT; j++) {
            lls_reset();
            for (uint16_t k = 0; k < lls_adc_ticks;) {
              if (adc_available()) {
                uint16_t val = adc_read();
                if (k > LLS_START)
                  lls_add(k, val);
                k++;
                if (val < LLS_SENSOR_THRESHOLD) {
                  keep_going = false;
                  break;
                }
              }
            }
            lls_save();
          }

          uint32_t t1 = millis();
          shutter_on();
          action_taken('P');
          /* perform lls */
          for (uint8_t j = 0; j < lls_saved_count; j++) {
            float a, b;
            lls_final(j, &a, &b);
            if (j < 10)
              Serial.print(' ');
            Serial.print(j);
            Serial.print(' ');
            if (a < 100)
              Serial.print(' ');
            Serial.print(a);
            char sign;
            if (b < 0) {
              sign = '-';
              b = -b;
            } else {
              sign = '+';
            }
            Serial.print(' ');
            Serial.print(sign);
            Serial.print(' ');
            Serial.print(b);
            Serial.print(' ');
            Serial.println('x');
          }
Serial.print("time_left ");
          int32_t time_left = SHUTTER_TIME - (millis() - t1);
Serial.println(time_left);
          if (time_left > 0)
            delay(time_left);
          shutter_off();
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
    calibrate_a_avg /= (float) calibrate_n;
    calibrate_b_avg /= (float) calibrate_n;
    Serial.print("calibrate result: n[");
    Serial.print(calibrate_n);
    Serial.print("] avg_a[");
    Serial.print(calibrate_a_avg);
    Serial.print("] avg_b[");
    brake_per_ms = calibrate_b_avg * ((16000 / 128) / 13);
    Serial.print(brake_per_ms);
    Serial.println(']');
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
      lls_time = 10;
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
      float calibrate_a_per_10ms;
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
      calibrate_a_per_10ms = -calibrate_a_avg;
      /* gather data at 15 */
      Serial.println("calibrating 15");
      bwd_time = 15;
      if (!action(+9, DO_CALIBRATE, 1000))
        break;
      calibrate_a_per_10ms += calibrate_a_avg;
      float result_per_ms = calibrate_a_per_10ms / 10.;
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
