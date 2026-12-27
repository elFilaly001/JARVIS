import { Controller, Get } from '@nestjs/common';

@Controller()
export class AppController {
  /** Is the back end up? */
  @Get()
  health() {
    return { status: 'ok' };
  }
}
