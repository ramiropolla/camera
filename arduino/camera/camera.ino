/* camera constants */
#define BRAKE_PER_MS     28
#define INTERPOLATE_FRAME

#if 0
// NOTE using 20W USB-C UGREEN power supply

// Olympus Trip 301
#define BRAKE_PER_MS 30
// SENSOR 0: 3200
// SENSOR 1: 1100
// FULL-FRAME
#define INTERPOLATE_FRAME

// Canon Prima BF-800
#define BRAKE_PER_MS 28
// SENSOR 0: 1300
// SENSOR 1: 3300
// FULL-FRAME
#define INTERPOLATE_FRAME

// Canon Prima BF-80
#define BRAKE_PER_MS 30
// SENSOR 0: 1400
// SENSOR 1: 1200
// HALF-FRAME
// #define INTERPOLATE_FRAME

#endif

/* hardware pins */
#define SHUTTER1 PD5
#define SHUTTER2 PD4
#define MOTOR1   PD2
#define MOTOR2   PD3
#define FLASH    PC2
#define FILM     PC5
#define ADC_PIN  PC0

/* config */
#define SHUTTER_TIME                   33
#define FLASH_TIME                      5
#define N_ENGAGE                        2
#define N_FILMALL                      16
#define SENSOR_THRESHOLD               32
#define DISCARD_OFF_N                   5
#define BRAKE_TIME_INIT                 5
#define BRAKE_PERCENTAGE_PER_ITERATION 60
#define BWD_BRAKE_TIME                 30
#define REWIND_TIMEOUT_MS            5000

static constexpr uint8_t brake_factor_per_ms = (100 * BRAKE_PER_MS) / BRAKE_PERCENTAGE_PER_ITERATION;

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

static uint8_t full_frame_counter = 0;
static int8_t frame_counter = 0;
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
  /* ADC enable, prescaler 128, with interrupt */
  ADCSRA  =  (1 << ADEN) | (1 << ADIE) | (1 << ADPS2) | (1 << ADPS1) | (1 << ADPS0);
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

static uint8_t get_motor_direction(void)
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

static uint8_t get_film_state(void)
{
  return PINC & FILM_MASK;
}

static void flash_on(void)
{
  PORTC |= FLASH_MASK;
}

static void flash_off(void)
{
  PORTC &= ~FLASH_MASK;
}

static void gpio_setup(void)
{
  /* Set flash pin as output */
  PORTC &= ~(1 << FLASH);
  DDRC  |=  (1 << FLASH);

  /* Set film sensor as input with internal pull-up */
  DDRC  &= ~(1 << FILM);
  PORTC |=  (1 << FILM);

  /* Set shutter and motor pins as output */
  PORTD &= ~(SHUTTER_MASK | MOTOR_MASK);
  DDRD  |=  (SHUTTER_MASK | MOTOR_MASK);
}

/******************************** ISR *********************************/

static volatile uint16_t adc_value;
static volatile uint16_t adc_tick_count;
static volatile uint16_t film_state_16_last;
static volatile uint16_t film_state_next_change_at;
#define SENSOR_READINGS      8
#define SENSOR_READINGS_MASK 7
static uint16_t sensor_count[SENSOR_READINGS][2];
static uint8_t sensor_count_i;
static volatile uint8_t new_frame;
static uint16_t new_frame_adc_tick_count;
#ifdef INTERPOLATE_FRAME
static bool do_interpolate_frame;
static uint16_t interpolate_down_counter;
#endif

static void clear_sensor_count(void)
{
  for (uint8_t i = 0; i < SENSOR_READINGS; i++) {
    sensor_count[i][0] = 0;
    sensor_count[i][1] = 0;
  }
  sensor_count_i = 0;
}

static void init_film_state(void)
{
  adc_value = 0;
  adc_tick_count = 0;
  film_state_16_last = get_film_state() ? 0xFFFF : 0x0000;
  film_state_next_change_at = ~film_state_16_last;
  new_frame = 0;
  new_frame_adc_tick_count = 0;
#ifdef INTERPOLATE_FRAME
  interpolate_down_counter = 0;
#endif
}

ISR(ADC_vect)
{
  /* read ADCW and clear ADIF. */
  adc_value = ADCW;

  /* increase adc_tick_count */
  adc_tick_count++;

  /* update sensor count */
  uint8_t film_state_new_reading = (get_film_state() ? 1 : 0);
  sensor_count[sensor_count_i][film_state_new_reading]++;

#ifdef INTERPOLATE_FRAME
  /* check for interpolated frame */
  if (interpolate_down_counter && --interpolate_down_counter == 0)
    new_frame = 2; /* INTERPOLATED FRAME */
#endif

  /* debounce state change using adc ticks (16 different in a row) */
  uint16_t film_state_16_new = (film_state_16_last << 1) | film_state_new_reading;
  if (film_state_16_new == film_state_next_change_at) {

    /* update debouncing variable */
    film_state_next_change_at = ~film_state_next_change_at;

    if (film_state_new_reading) {
#ifdef INTERPOLATE_FRAME
      /* update interpolated frame counter */
      if (do_interpolate_frame) {
        interpolate_down_counter = (adc_tick_count - new_frame_adc_tick_count) >> 1;
        /* at least 50ms (50 / 0.104 = 480) */
        if (interpolate_down_counter < 480)
          interpolate_down_counter = 0;
      }
#endif

      /* update sensor count index */
      sensor_count_i = (sensor_count_i + 1) & SENSOR_READINGS_MASK;

      /* set new frame */
      new_frame = 1; /* real frame */
      new_frame_adc_tick_count = adc_tick_count;
    }
  }
  film_state_16_last = film_state_16_new;
}

static void adc_isr_delay_n(uint16_t discard_n)
{
  cli();
  uint16_t count_to = adc_tick_count + discard_n;
  sei();
  uint16_t local_adc_tick_count;
  do {
    cli();
    local_adc_tick_count = adc_tick_count;
    sei();
  } while (local_adc_tick_count != count_to);
}

static void adc_isr_delay_ms(uint16_t discard_ms)
{
  uint16_t discard_n = ms_to_sample_count(discard_ms);
  adc_isr_delay_n(discard_n);
}

static uint16_t get_adc_value(void)
{
  uint16_t ret;
  cli();
  ret = adc_value;
  sei();
  return ret;
}

/**********************************************************************/
static void motor_tick(uint8_t discard_bwd_ms, uint8_t discard_off_n)
{
  /* bwd for discard_bwd_n readings */
  if (discard_bwd_ms > 0) {
    motor_bwd();
    adc_isr_delay_ms(discard_bwd_ms);
  }
  /* turn it off, discard discard_off_n readings, and read 1 value */
  motor_off();
  adc_isr_delay_n(discard_off_n + 1);
}

static void motor_coast(void)
{
  while (get_adc_value() > SENSOR_THRESHOLD);
}

static void motor_brake(void)
{
  uint8_t dir = get_motor_direction();
  if (dir == MOTOR_BWD) {
    /* brake for a while, open loop, no worries... */
    motor_fwd();
    adc_isr_delay_ms(BWD_BRAKE_TIME);
    /* turn motor off */
    motor_off();
  } else if (dir == MOTOR_FWD) {
    uint32_t t = millis();
    motor_tick(BRAKE_TIME_INIT, DISCARD_OFF_N);
    while (get_adc_value() > SENSOR_THRESHOLD) {
      last_brake_count++;
      bwd_time = get_adc_value() / brake_factor_per_ms;
      motor_tick(bwd_time, DISCARD_OFF_N);
    }
    last_brake_time = millis() - t;
  }
}

/**********************************************************************/
static void photo(void)
{
  shutter_on();
  adc_isr_delay_ms(SHUTTER_TIME);
  shutter_off();
}

/**********************************************************************/
static void flash(void)
{
  flash_on();
  adc_isr_delay_ms(FLASH_TIME);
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
  if (frame_counter >= 0 && frame_counter <= 9) {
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

static float calibrate_avg;
static bool action(int8_t n, uint8_t action, uint16_t watchdog_time)
{
  uint8_t calibrate_n;
  uint8_t go_forward = (n > 0);
  if (!go_forward)
    n = -n;
  if (action == DO_CALIBRATE) {
    calibrate_avg = 0;
    calibrate_n = 0;
  } else if (action == DO_SENSOR) {
    clear_sensor_count();
  }
  action_start_time = millis();
  action_last_time = action_start_time;
  frame_counter = 0;
  for (int8_t action_idx = 0; action_idx < n; action_idx++) {
    uint32_t watchdog_start_time = millis();
    if (go_forward) {
      motor_fwd();
    } else {
      motor_bwd();
    }
    while ( 42 ) {
      uint32_t t = millis();

      /* watchdog */
      if ((t - watchdog_start_time) >= watchdog_time) {
        motor_off();
        Serial.print(t - action_start_time);
        Serial.print(' ');
        Serial.println("watchdog");
        return false;
      }

      /* wait for new frame */
      if (!new_frame)
        continue;

      /* increase/decrease frame_counter */
      if (go_forward) {
        if (new_frame == 1)
          full_frame_counter++;
        frame_counter++;
      } else {
        if (new_frame == 1)
          full_frame_counter--;
        frame_counter--;
      }

      /* consume frame */
      new_frame = 0;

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
          motor_tick(bwd_time, DISCARD_OFF_N);
          if (action_idx > 0) {
            calibrate_avg += get_adc_value();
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
      Serial.print(sensor_count[i][1]);
      Serial.print(" total: ");
      Serial.println(sensor_count[i][0] + sensor_count[i][1]);
    }
  }
  return true;
}

/**********************************************************************/

void loop()
{
  float calibrate_per_10ms;
  while (Serial.available() > 0) {
#ifdef INTERPOLATE_FRAME
    do_interpolate_frame = false;
#endif

    uint8_t c = Serial.read();
    switch (c) {

    /* engage */
    case 'e':
      Serial.println("engaging");
      action(+N_ENGAGE,  DO_NOTHING, 2000);
      full_frame_counter = 0;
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
#ifdef INTERPOLATE_FRAME
      do_interpolate_frame = true;
#endif
      Serial.println("photo");
      action(+N_FILMALL, DO_PHOTO,   1000);
      break;

    /* take N_FILMALL flashes */
    case 'x':
#ifdef INTERPOLATE_FRAME
      do_interpolate_frame = true;
#endif
      Serial.println("flash");
      shutter_on();
      action(+N_FILMALL, DO_FLASH,   1000);
      shutter_off();
      break;

    /* rewind */
    case 'r':
rewind:
      Serial.print("rewinding ");
      Serial.print(full_frame_counter);
      Serial.println(" full frames");
      if (full_frame_counter > 0)
        action(-full_frame_counter, DO_NOTHING, REWIND_TIMEOUT_MS);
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

  init_film_state();

  /* enable interrupts */
  sei();

  Serial.begin(115200);
  Serial.println("hi");
}
