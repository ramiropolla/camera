/* camera constants */
#define BRAKE_PER_MS      34
#define EXTRAPOLATE_FRAME  1

/* config */
#define SHUTTER_TIME_MS                  16
#define FLASH_TIME_MS                     5
#define N_ENGAGE                          2
#define N_MOTION_SENSOR                   6
#define N_FILMALL                        70
#define N_DISCARD_ADC_FOR_BACKEMF         5
#define BACKEMF_THRESHOLD                24
#define BRAKE_TIME_INIT                   5
#define BRAKE_PERCENTAGE_PER_ITERATION   60
#define BRAKE_TIME_BWD                   30
#define REWIND_TIMEOUT_MS              5000

#if 0
// Same results with:
//  - 20W USB-C UGREEN power supply
//  - my iniu power bank
//  - my laptop

// Olympus Trip 301
#define BRAKE_PER_MS      34
#define EXTRAPOLATE_FRAME  1
//  0: 1131 1: 3260 total: 4391
// FULL FRAME = 456.66ms
// HALF FRAME = 228.33ms
// with flash: 4 to 5+ fps

// Canon Prima BF-800
#define BRAKE_PER_MS      28
#define EXTRAPOLATE_FRAME  1
//  0: 3118 1: 1262 total: 4380
// FULL FRAME = 455.52ms
// HALF FRAME = 227.76ms
// with flash: 4 to 5+ fps
/* focal length: 28mm */
/* effective aperture: (measured) ~3.75mm */
#define APERTURE         7.467

// Canon Prima BF-80
#define BRAKE_PER_MS      30
#define EXTRAPOLATE_FRAME  0
// 0: 1661 1: 1849 total: 3510
// HALF FRAME = 365.04
// with flash: 3 to 4- fps
// This one is too slow, but the motion sensor is half-frame, so it could
// be used for stop motion or multiple exposure.

#endif

/* hardware pins */
#define SHUTTER1 PD5
#define SHUTTER2 PD4
#define MOTOR1   PD2
#define MOTOR2   PD3
#define FLASH    PC2
#define FILM     PC5
#define ADC_PIN  PC0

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

static uint16_t bwd_time;
static uint8_t last_brake_count = 0;
static uint8_t last_brake_time = 0;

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

static uint8_t get_motion_sensor_state(void)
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

/******************************** ISR *********************************/

/* adc */
static volatile uint16_t adc_value;
static volatile uint16_t adc_tick_count;

/* debouncer */
static uint16_t debouncer_16_last;
static uint16_t debouncer_16_change;

/* motion sensor */
static uint16_t motion_sensor_state_last_change;
static uint16_t motion_sensor_state_count_0;
static uint16_t motion_sensor_state_count_1;
static int8_t full_frame_counter;

static volatile uint8_t new_frame;
static uint16_t new_frame_adc_tick_count;

#if EXTRAPOLATE_FRAME
/* extrapolation */
static bool do_extrapolate_frame;
static uint16_t extrapolate_initial_extra_ticks;
static uint16_t extrapolate_counter;
#endif

static void init_film_state(void)
{
  /* adc */
  adc_value = 0;
  adc_tick_count = 0;

  /* debouncer */
  debouncer_16_last = get_motion_sensor_state() ? 0xFFFF : 0x0000;
  debouncer_16_change = ~debouncer_16_last;

  /* motion sensor */
  motion_sensor_state_last_change = 0;
  motion_sensor_state_count_0 = 0;
  motion_sensor_state_count_1 = 0;
  full_frame_counter = 0;

  new_frame = 0;
  new_frame_adc_tick_count = 0;

#if EXTRAPOLATE_FRAME
  /* extrapolation */
  extrapolate_counter = 0;
#endif
}

ISR(ADC_vect)
{
  /* adc */
  adc_value = ADCW;
  adc_tick_count++;

#if EXTRAPOLATE_FRAME
  /* check for extrapolated frame */
  if (extrapolate_counter && --extrapolate_counter == 0)
    new_frame = 2; /* EXTRAPOLATED FRAME */
#endif

  /* debounce state change using adc ticks (16 different in a row) */
  uint8_t motion_sensor_state = (get_motion_sensor_state() ? 1 : 0);
  uint16_t debouncer_16_new = (debouncer_16_last << 1) | motion_sensor_state;
  if (debouncer_16_new == debouncer_16_change) {
    debouncer_16_change = ~debouncer_16_change;

    /* update motion sensor state count */
    uint16_t motion_sensor_state_count = adc_tick_count - motion_sensor_state_last_change;
    if (motion_sensor_state)
      motion_sensor_state_count_1 = motion_sensor_state_count;
    else
      motion_sensor_state_count_0 = motion_sensor_state_count;
    motion_sensor_state_last_change = adc_tick_count;

    /* new full frame */
    if (motion_sensor_state) {
      uint8_t dir = get_motor_direction();
      if (dir == MOTOR_FWD)
        full_frame_counter++;
      else if (dir == MOTOR_BWD)
        full_frame_counter--;

#if EXTRAPOLATE_FRAME
      /* extrapolation */
      if (do_extrapolate_frame) {
        extrapolate_counter = (extrapolate_initial_extra_ticks + adc_tick_count - new_frame_adc_tick_count) >> 1;
        extrapolate_initial_extra_ticks = 0;
        /* at least 100ms (100 / 0.104 = 962) */
        if (extrapolate_counter < 962)
          extrapolate_counter = 0;
      }
#endif

      /* set new frame */
      new_frame = 1; /* real frame */
      new_frame_adc_tick_count = adc_tick_count;
    }
  }
  debouncer_16_last = debouncer_16_new;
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
static void motor_tick(uint8_t discard_bwd_ms)
{
  /* bwd for discard_bwd_n readings */
  if (discard_bwd_ms > 0) {
    motor_bwd();
    adc_isr_delay_ms(discard_bwd_ms);
  }
  /* turn it off, discard N_DISCARD_ADC_FOR_BACKEMF readings, and read 1 value */
  motor_off();
  adc_isr_delay_n(N_DISCARD_ADC_FOR_BACKEMF + 1);
}

static void motor_coast(void)
{
  while (get_adc_value() > BACKEMF_THRESHOLD);
}

static void motor_brake(void)
{
  uint8_t dir = get_motor_direction();
  if (dir == MOTOR_BWD) {
    /* brake for a while, open loop, no worries... */
    motor_fwd();
    adc_isr_delay_ms(BRAKE_TIME_BWD);
    /* turn motor off */
    motor_off();
  } else if (dir == MOTOR_FWD) {
    uint32_t t = millis();
    motor_tick(BRAKE_TIME_INIT);
    while (get_adc_value() > BACKEMF_THRESHOLD) {
      last_brake_count++;
      bwd_time = get_adc_value() / brake_factor_per_ms;
      motor_tick(bwd_time);
    }
    last_brake_time = millis() - t;
  }
}

/**********************************************************************/
static void photo(void)
{
  shutter_on();
  adc_isr_delay_ms(SHUTTER_TIME_MS);
  shutter_off();
}

/**********************************************************************/
static void flash(void)
{
  flash_on();
  adc_isr_delay_ms(FLASH_TIME_MS);
  flash_off();
}

/**********************************************************************/
#define DO_NOTHING       0
#define DO_PHOTO         1
#define DO_FLASH         2
#define DO_CALIBRATE     3
#define DO_MOTION_SENSOR 4

static uint32_t action_start_time;
static uint32_t action_last_time;
static void action_taken(uint8_t action_idx, char c, bool extrapolated)
{
  static uint32_t last_t = 0;
  uint32_t t = millis();
  Serial.print(c);
  Serial.print(' ');
  if (action_idx >= 0 && action_idx <= 9) {
    Serial.print(' ');
  }
  Serial.print(action_idx);
  Serial.print(' ');
  Serial.print(t - action_last_time);
  Serial.print(' ');

  Serial.print('[');
  Serial.print(extrapolated ? 'x' : ' ');
  Serial.print(']');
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
static bool action(int8_t signed_n, uint8_t action, uint16_t watchdog_time)
{
  uint8_t calibrate_n;
  uint8_t go_forward = (signed_n > 0);
  uint8_t n = go_forward ? signed_n : -signed_n;
  if (action == DO_CALIBRATE) {
    calibrate_avg = 0;
    calibrate_n = 0;
  }

  /* consume leftover extrapolated frame */
  new_frame = 0;

  action_start_time = millis();
  action_last_time = action_start_time;
  for (uint8_t action_idx = 0; action_idx < n; action_idx++) {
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

      bool extrapolated = (new_frame == 2);

      /* consume frame */
      new_frame = 0;

      /* perform action */
      switch (action) {
      case DO_NOTHING:
        action_taken(action_idx, 'N', extrapolated);
        break;
      case DO_PHOTO:
        motor_brake();
        action_taken(action_idx, 'P', extrapolated);
        photo();
#if EXTRAPOLATE_FRAME
        if (action_idx == 0) {
          extrapolate_initial_extra_ticks = ms_to_sample_count(SHUTTER_TIME_MS + BRAKE_TIME_BWD);
          do_extrapolate_frame = true;
        }
#endif
        break;
      case DO_FLASH:
        action_taken(action_idx, 'F', extrapolated);
        flash();
#if EXTRAPOLATE_FRAME
        extrapolate_initial_extra_ticks = 0;
        do_extrapolate_frame = true;
#endif
        break;
      case DO_CALIBRATE:
        motor_tick(bwd_time);
        if (action_idx > 0) {
          calibrate_avg += get_adc_value();
          calibrate_n++;
        }

        /* coast until sensor threshold */
        motor_coast();

        action_taken(action_idx, 'P', extrapolated);
        photo();
        break;
      case DO_MOTION_SENSOR:
        {
          cli();
          uint16_t local_motion_sensor_state_count_0 = motion_sensor_state_count_0;
          uint16_t local_motion_sensor_state_count_1 = motion_sensor_state_count_1;
          motion_sensor_state_count_0 = 0;
          motion_sensor_state_count_1 = 0;
          sei();
          if (action_idx > 0) {
            Serial.print(" 0: ");
            Serial.print(local_motion_sensor_state_count_0);
            Serial.print(" 1: ");
            Serial.print(local_motion_sensor_state_count_1);
            Serial.print(" total: ");
            Serial.println(local_motion_sensor_state_count_0 + local_motion_sensor_state_count_1);
          }
        }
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
  }
  return true;
}

/**********************************************************************/

#define SERIAL_PRINT_VAL(name) do { \
  Serial.print(' ');                \
  Serial.print(#name);              \
  Serial.print(':');                \
  uint8_t n = 32 - sizeof(#name);   \
  while (n--)                       \
    Serial.print(' ');              \
  Serial.println(name);             \
} while (false)

void loop()
{
  float calibrate_per_10ms;
  while (Serial.available() > 0) {
#if EXTRAPOLATE_FRAME
    do_extrapolate_frame = false;
#endif

    uint8_t c = Serial.read();
    switch (c) {

    /* info */
    case '?':
      Serial.println("Camera config:");
      SERIAL_PRINT_VAL(BRAKE_PER_MS);
      SERIAL_PRINT_VAL(EXTRAPOLATE_FRAME);
      SERIAL_PRINT_VAL(SHUTTER_TIME_MS);
      SERIAL_PRINT_VAL(FLASH_TIME_MS);
      SERIAL_PRINT_VAL(N_ENGAGE);
      SERIAL_PRINT_VAL(N_MOTION_SENSOR);
      SERIAL_PRINT_VAL(N_FILMALL);
      SERIAL_PRINT_VAL(N_DISCARD_ADC_FOR_BACKEMF);
      SERIAL_PRINT_VAL(BACKEMF_THRESHOLD);
      SERIAL_PRINT_VAL(BRAKE_TIME_INIT);
      SERIAL_PRINT_VAL(BRAKE_PERCENTAGE_PER_ITERATION);
      SERIAL_PRINT_VAL(BRAKE_TIME_BWD);
      SERIAL_PRINT_VAL(REWIND_TIMEOUT_MS);
      break;

    /* engage */
    case 'e':
      Serial.println("engaging");
      action(+N_ENGAGE,  DO_NOTHING, 2000);
      full_frame_counter = 0;
print_full_frame_counter:
      Serial.print("full_frame_counter: ");
      Serial.println(full_frame_counter);
      break;

    /* disengage */
    case 'd':
      Serial.println("disengaging");
      action(-N_ENGAGE,  DO_NOTHING, 2000);
      goto print_full_frame_counter;

    /* read film sensor */
    case 'S':
      Serial.println("motion sensor");
      action(+N_MOTION_SENSOR, DO_MOTION_SENSOR, 2000);
      goto print_full_frame_counter;

    /* calibrate */
    case 'C':
      /* informative */
      Serial.println("calibrating 0");
      bwd_time = 0;
      if (!action(+4, DO_CALIBRATE, 1000))
        goto print_full_frame_counter;

      /* gather data at 5 */
      Serial.println("calibrating 5");
      bwd_time = 5;
      if (!action(+9, DO_CALIBRATE, 1000))
        goto print_full_frame_counter;
      calibrate_per_10ms = calibrate_avg;

      /* gather data at 15 */
      Serial.println("calibrating 15");
      bwd_time = 15;
      if (!action(+9, DO_CALIBRATE, 1000))
        goto print_full_frame_counter;
      calibrate_per_10ms -= calibrate_avg;

      Serial.print("brake_per_ms: ");
      Serial.println(calibrate_per_10ms / 10.);

      goto rewind;

    /* take N_FILMALL photos */
    case 'p':
      Serial.println("photo");
      action(+N_FILMALL, DO_PHOTO,   1000);
      goto print_full_frame_counter;

    /* take N_FILMALL flashes */
    case 'x':
      Serial.println("flash");
      shutter_on();
      action(+N_FILMALL, DO_FLASH,   1000);
      shutter_off();
      goto print_full_frame_counter;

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
      goto print_full_frame_counter;

    /* rewind 1 */
    case '-':
      Serial.println("back 1");
      action(-1,         DO_NOTHING, 1000);
      goto print_full_frame_counter;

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
  Serial.println("** Camera ready");
}
